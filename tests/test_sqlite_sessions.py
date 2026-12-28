"""Independent SQLite sessions on disposable homes only."""
import errno
import json
import os
import sqlite3
import subprocess
import sys
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from test_regressions import ProviderCase, ax


class Sessions(ProviderCase):
    @unittest.skipUnless(sys.platform.startswith('linux'), 'SQLite POSIX lock bytes')
    def test_reader_lock_survives_second_session(self):
        # A same-process probe would silently upgrade the reader's lock.
        probe = """
import errno, fcntl, sys
with open(sys.argv[1], 'r+b') as f:
    try:
        fcntl.lockf(f, fcntl.LOCK_EX | fcntl.LOCK_NB, 510, 0x40000002)
    except OSError as e:
        if e.errno not in (errno.EACCES, errno.EAGAIN):
            raise
        print('locked')
    else:
        print('free')
"""
        def check():
            state = subprocess.check_output(
                [sys.executable, '-c', probe, str(self.home / 'aigentx_memory.db')],
                text=True, timeout=10,
            )
            self.assertEqual(state.strip(), 'locked')

        with self.p._conn as reader:
            reader.execute('BEGIN')
            reader.execute('SELECT count(*) FROM facts').fetchone()
            check()
            self.open()
            self.assertTrue(reader.in_transaction)
            check()

    def test_parallel_sessions_keep_all_writes(self):
        start = threading.Barrier(4, timeout=15)

        def writer(number):
            provider = ax.plugin.memory_factory()
            try:
                start.wait()
                provider.initialize(str(number), hermes_home=self.home)
                for i in range(8):
                    result = json.loads(provider.handle_tool_call(
                        'aigentx_remember', {'text': f'Orchid ledger {number} item {i}'}
                    ))
                    self.assertTrue(result.get('stored'), result)
            finally:
                provider.shutdown()

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(writer, range(4)))
        self.p.shutdown()
        self.open()
        self.assertEqual(len(self.items()), 32)
        self.assertEqual(self.call('health')['integrity'], 'ok')
        self.assertIn('Orchid', self.p.prefetch('Orchid ledger'))

    def damage_pages(self, tables=('facts_fts_data', 'facts_fts_content')):
        self.save('Opal ink blue', key='opal.ink')
        current = self.save('Opal ink green', key='opal.ink', entities=['Sunbird'])
        db = self.p._conn
        before = [tuple(row) for row in db.execute('SELECT * FROM facts ORDER BY id')]
        size = db.execute('PRAGMA page_size').fetchone()[0]
        roots = [db.execute('SELECT rootpage FROM sqlite_master WHERE name=?',
                            (table,)).fetchone()[0] for table in tables]
        self.p.shutdown()
        # Only modify this closed, disposable fixture. Invalidate b-tree headers.
        with (self.home / 'aigentx_memory.db').open('r+b') as file:
            for root in roots:
                self.assertGreater(root, 1)
                file.seek((root - 1) * size)
                file.write(bytes(1))
        return current, before

    def test_nondefault_wal_page_size(self):
        db = self.p._conn
        size = 8192 if db.execute('PRAGMA page_size').fetchone()[0] != 8192 else 2048
        db.execute('PRAGMA journal_mode=DELETE')
        db.execute(f'PRAGMA page_size={size}')
        db.execute('VACUUM')
        self.assertEqual(db.execute('PRAGMA journal_mode=WAL').fetchone()[0], 'wal')
        _, before = self.damage_pages()
        self.open()
        db = self.p._conn
        self.assertEqual(db.execute('PRAGMA page_size').fetchone()[0], size)
        self.assertEqual([tuple(r) for r in db.execute('SELECT * FROM facts ORDER BY id')], before)
        self.assertIn('green', self.p.prefetch('Sunbird'))

    def test_recovery_preserves_existing_canonical_value(self):
        fid = self.save('Synthetic cobalt notebook')
        with self.p._conn as db:
            db.execute('UPDATE facts SET canonical=? WHERE id=?', ('legacy form', fid))
        _, before = self.damage_pages()
        self.open()
        db = self.p._conn
        self.assertEqual([tuple(r) for r in db.execute('SELECT * FROM facts ORDER BY id')], before)
        self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        hits = db.execute("SELECT rowid FROM facts_fts WHERE facts_fts MATCH 'cobalt'")
        self.assertEqual([r[0] for r in hits], [fid])

    def test_shadow_page_recovery(self):
        current, before = self.damage_pages()
        self.open()
        db = self.p._conn
        self.assertEqual([tuple(row) for row in db.execute('SELECT * FROM facts ORDER BY id')], before)
        self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        self.assertEqual([row[0] for row in db.execute('SELECT rowid FROM facts_fts')], [current])
        self.assertIn('green', self.p.prefetch('Sunbird'))
        self.assertEqual(len(self.call('history', id=current)['results']), 2)
        self.assertGreater(self.save('Jade notebook'), current)
        self.p.shutdown()
        self.open()
        self.assertIn('Jade', self.p.prefetch('Jade notebook'))

    def test_post_repair_symlink_refused(self):
        self.damage_pages()
        path = self.home / 'aigentx_memory.db'
        other = self.home / 'other.db'
        other.touch()
        recover = self.p._recover_shadow_pages

        def swap(*args):
            recover(*args)
            path.rename(self.home / 'repaired.db')
            try:
                path.symlink_to(other)
            except OSError as exc:
                self.skipTest(str(exc))

        with patch.object(self.p, '_recover_shadow_pages', swap):
            with self.assertRaises(ValueError):
                self.p.initialize('retry', hermes_home=self.home)
        self.assertIsNone(self.p._conn)
        self.assertEqual(other.stat().st_size, 0)

    def test_post_repair_future_version_before_wal(self):
        self.damage_pages()
        path = self.home / 'aigentx_memory.db'
        recover = self.p._recover_shadow_pages

        def upgrade(*args):
            recover(*args)
            db = sqlite3.connect(path)
            try:
                db.execute('PRAGMA journal_mode=DELETE')
                db.execute('PRAGMA user_version=99')
            finally:
                db.close()
            self.future_image = path.read_bytes()

        with patch.object(self.p, '_recover_shadow_pages', upgrade):
            with self.assertRaisesRegex(ValueError, 'Newer'):
                self.p.initialize('retry', hermes_home=self.home)
        self.assertIsNone(self.p._conn)
        self.assertTrue(path.read_bytes() == self.future_image, 'future store modified')

    @unittest.skipUnless(sys.platform.startswith('linux'), 'SQLite Unix VFS resolves links')
    def test_transient_link_during_connect(self):
        self.p.shutdown()
        path = self.home / 'aigentx_memory.db'
        other = self.home / 'other.db'
        other.touch()
        original = self.home / 'original.db'
        connect = sqlite3.connect

        def redirect(*args, **kwargs):
            path.rename(original)
            try:
                path.symlink_to(other)
            except OSError as exc:
                self.skipTest(str(exc))
            try:
                return connect(*args, **kwargs)
            finally:
                path.unlink()
                original.rename(path)

        with patch.object(sqlite3, 'connect', redirect):
            with self.assertRaises(ValueError):
                self.open()
        self.assertEqual(other.stat().st_size, 0)

    def test_exclusive_connection_refuses_redirect(self):
        self.damage_pages()
        other = self.home / 'other.db'
        other.touch()
        connect = sqlite3.connect

        def redirect(database, **kwargs):
            if kwargs.get('timeout') == 0:
                database = other.as_uri() + '?mode=rw'
            return connect(database, **kwargs)

        with patch.object(sqlite3, 'connect', redirect):
            with self.assertRaisesRegex(ValueError, 'redirected'):
                self.open()
        self.assertEqual(other.stat().st_size, 0)

    def test_interrupted_backup_retains_exclusion_and_rolls_back(self):
        self.damage_pages()
        path = self.home / 'aigentx_memory.db'
        before = path.read_bytes()
        probe = """
import sqlite3, sys
db = sqlite3.connect(sys.argv[1], timeout=0)
try:
    db.execute('SELECT count(*) FROM facts').fetchone()
except sqlite3.OperationalError as exc:
    if str(exc) != 'database is locked':
        raise
    print('locked')
else:
    print('readable')
finally:
    db.close()
"""
        def reader():
            return subprocess.check_output(
                [sys.executable, '-c', probe, str(path)], text=True, timeout=10,
            ).strip()

        def interrupt(status, remaining, total):
            self.assertTrue(0 < remaining < total)
            raise sqlite3.OperationalError('interrupted backup')

        class Interruptible(sqlite3.Connection):
            def backup(clean, source):
                # After BEGIN EXCLUSIVE has committed, before backup starts.
                self.assertFalse(source.in_transaction)
                self.assertEqual(reader(), 'locked')
                super().backup(source, pages=1, progress=interrupt)

        connect = sqlite3.connect

        def inject(database, **kwargs):
            if database == ':memory:':
                kwargs['factory'] = Interruptible
            return connect(database, **kwargs)

        self.assertEqual(reader(), 'readable')
        with patch.object(sqlite3, 'connect', inject):
            with self.assertRaisesRegex(sqlite3.OperationalError, 'interrupted backup'):
                self.open()
        self.assertIsNone(self.p._conn)
        self.assertEqual(reader(), 'readable')
        self.assertEqual(path.read_bytes(), before)
        self.open()
        self.assertIn('green', self.p.prefetch('Sunbird'))

    def test_repair_refuses_busy_store(self):
        _, before = self.damage_pages()
        db = sqlite3.connect(self.home / 'aigentx_memory.db')
        try:
            db.execute('BEGIN')
            self.assertEqual(db.execute('SELECT * FROM facts ORDER BY id').fetchall(), before)
            with self.assertRaises(sqlite3.DatabaseError):
                self.open()
            self.assertIsNone(self.p._conn)
        finally:
            db.close()
        self.open()
        self.assertIn('green', self.p.prefetch('Sunbird'))

    def test_repair_refuses_source_damage(self):
        self.damage_pages(('facts', 'facts_fts_data'))
        path = self.home / 'aigentx_memory.db'
        before = path.read_bytes()
        with self.assertRaises(sqlite3.DatabaseError):
            self.open()
        self.assertIsNone(self.p._conn)
        self.assertEqual(path.read_bytes(), before)

    def test_failed_rebuild_does_not_publish(self):
        self.damage_pages()
        path = self.home / 'aigentx_memory.db'
        before = path.read_bytes()
        error = sqlite3.OperationalError('synthetic')
        error.sqlite_errorname = 'SQLITE_IOERR_WRITE'
        with patch.object(self.p, '_index', side_effect=error):
            with self.assertRaises(sqlite3.OperationalError):
                self.p.initialize('retry', hermes_home=self.home)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.call('health')['error'], 'storage_io_error')
        self.open()
        self.assertIn('green', self.p.prefetch('Sunbird'))
    def test_short_database_is_preserved_and_reported(self):
        self.save('Synthetic bluebell')
        size = self.p._conn.execute('PRAGMA page_size').fetchone()[0]
        self.p.shutdown()
        path = self.home / 'aigentx_memory.db'
        short = path.read_bytes()[:-4 * size]
        self.assertGreater(len(short), size)
        path.write_bytes(short)
        with self.assertRaises(sqlite3.DatabaseError):
            self.open()
        self.assertEqual(path.read_bytes(), short)
        for op in ('health', 'remember'):
            self.assertEqual(self.call(op, text='Synthetic'), {'error': 'database_corrupt'})

    def test_peer_shutdown_leaves_live_wal_to_sqlite(self):
        peer = self.p
        self.open()
        self.save('Synthetic peony')
        wal = self.home / 'aigentx_memory.db-wal'
        self.assertGreater(wal.stat().st_size, 0)
        peer.shutdown()
        self.assertGreater(wal.stat().st_size, 0)
        self.p.shutdown()
        self.open()
        self.assertIn('peony', self.p.prefetch('peony'))

    @unittest.skipUnless(sys.platform.startswith('linux'), 'Regular-file mknod')
    def test_private_creation_without_hard_links(self):
        self.p.shutdown()
        self.home = self.home / 'new #1 ? café'
        with patch.object(os, 'link', side_effect=OSError(errno.EOPNOTSUPP, 'unsupported')):
            self.open()
            self.assertEqual((self.home / 'aigentx_memory.db').stat().st_mode & 0o777, 0o600)
            fid = self.save('Orchid notebook')
            self.p.shutdown()
            self.open()
            self.assertEqual(self.items()[0]['id'], fid)

    @unittest.skipUnless(os.name == 'posix', 'POSIX atomic creation')
    def test_concurrent_creator_preserves_winner(self):
        self.p.shutdown()
        self.home = self.home / 'new'
        link = os.link
        winner = ax.plugin.memory_factory()
        self.addCleanup(winner.shutdown)

        def race(src, dst):
            with patch.object(os, 'link', link):
                winner.initialize('winner', hermes_home=self.home)
                winner.handle_tool_call('aigentx_remember', {'text': 'Orchid winner'})
            return link(src, dst)

        with patch.object(os, 'link', race):
            self.open()
        self.assertEqual([item['text'] for item in self.items()], ['Orchid winner'])

    def test_shadow_page_recovery_from_legacy_v3_schema(self):
        current = self.save('Sunbird uses blue', key='sunbird.theme', entities=['Sunbird'])
        current = self.save('Sunbird uses green', key='sunbird.theme', entities=['Sunbird'])
        db = self.p._conn
        db.execute('PRAGMA user_version=3')
        db.execute('ALTER TABLE facts DROP COLUMN other_builtin_kind')
        db.commit()
        cols = [r[1] for r in db.execute('PRAGMA table_info(facts)')]
        self.assertNotIn('other_builtin_kind', cols)
        before = [tuple(r) for r in db.execute(f"SELECT {','.join(cols)} FROM facts ORDER BY id")]
        size = db.execute('PRAGMA page_size').fetchone()[0]
        roots = [
            r[0]
            for r in db.execute(
                "SELECT rootpage FROM sqlite_master WHERE name LIKE 'facts_fts_%' AND rootpage > 0"
            )
        ]
        self.p.shutdown()
        with (self.home / 'aigentx_memory.db').open('r+b') as file:
            for root in roots:
                self.assertGreater(root, 1)
                file.seek((root - 1) * size)
                file.write(bytes(1))
        self.open()
        db = self.p._conn
        self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 4)
        self.assertEqual(
            [tuple(r) for r in db.execute(f"SELECT {','.join(cols)} FROM facts ORDER BY id")],
            before,
        )
        self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        self.assertIn('green', self.p.prefetch('Sunbird'))
        self.assertEqual(len(self.call('history', id=current)['results']), 2)

    def test_shadow_page_recovery_rejects_unexpected_extra_table(self):
        self.save('Synthetic cedar note')
        with self.p._conn as db:
            db.execute('CREATE TABLE rogue(x TEXT)')
        self.damage_pages()
        with self.assertRaises(sqlite3.DatabaseError):
            self.p.initialize('rogue-check', hermes_home=self.home)

    def test_shadow_page_recovery_rejects_missing_other_column(self):
        self.save('Synthetic birch note')
        db = self.p._conn
        db.execute('ALTER TABLE facts DROP COLUMN verified_at')
        db.commit()
        size = db.execute('PRAGMA page_size').fetchone()[0]
        roots = [
            r[0]
            for r in db.execute(
                "SELECT rootpage FROM sqlite_master WHERE name LIKE 'facts_fts_%' AND rootpage > 0"
            )
        ]
        self.p.shutdown()
        with (self.home / 'aigentx_memory.db').open('r+b') as file:
            for root in roots:
                self.assertGreater(root, 1)
                file.seek((root - 1) * size)
                file.write(bytes(1))
        with self.assertRaises(sqlite3.DatabaseError):
            self.p.initialize('missing-col-check', hermes_home=self.home)

    def test_shadow_page_recovery_rejects_generated_facts_column(self):
        self.save('Synthetic willow note')
        db = self.p._conn
        db.execute('PRAGMA user_version=3')
        db.execute('ALTER TABLE facts DROP COLUMN other_builtin_kind')
        db.execute(
            "ALTER TABLE facts ADD COLUMN gen_col TEXT GENERATED ALWAYS AS (text || '!') VIRTUAL"
        )
        db.commit()
        size = db.execute('PRAGMA page_size').fetchone()[0]
        roots = [
            r[0]
            for r in db.execute(
                "SELECT rootpage FROM sqlite_master WHERE name LIKE 'facts_fts_%' AND rootpage > 0"
            )
        ]
        self.p.shutdown()
        path = self.home / 'aigentx_memory.db'
        with path.open('r+b') as file:
            for root in roots:
                self.assertGreater(root, 1)
                file.seek((root - 1) * size)
                file.write(bytes(1))
        before = path.read_bytes()
        with self.assertRaises(sqlite3.DatabaseError):
            self.p.initialize('generated-col-check', hermes_home=self.home)
        self.assertEqual(path.read_bytes(), before)

    def test_shadow_page_recovery_rejects_inconsistent_v4_missing_other_builtin_kind(self):
        self.save('Synthetic maple note')
        db = self.p._conn
        db.execute('PRAGMA user_version=4')
        db.execute('ALTER TABLE facts DROP COLUMN other_builtin_kind')
        db.commit()
        size = db.execute('PRAGMA page_size').fetchone()[0]
        roots = [
            r[0]
            for r in db.execute(
                "SELECT rootpage FROM sqlite_master WHERE name LIKE 'facts_fts_%' AND rootpage > 0"
            )
        ]
        self.p.shutdown()
        path = self.home / 'aigentx_memory.db'
        with path.open('r+b') as file:
            for root in roots:
                self.assertGreater(root, 1)
                file.seek((root - 1) * size)
                file.write(bytes(1))
        before = path.read_bytes()
        with self.assertRaises(sqlite3.DatabaseError):
            self.p.initialize('inconsistent-v4-check', hermes_home=self.home)
        self.assertEqual(path.read_bytes(), before)