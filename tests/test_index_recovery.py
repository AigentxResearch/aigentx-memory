"""Use real SQLite FTS5 segments, disposable homes and synthetic records only."""
import sqlite3
from unittest.mock import patch

from test_regressions import ProviderCase


class IndexRecovery(ProviderCase):
    def damage_index(self, version):
        with self.p._conn as db:
            if version == 2:
                db.execute('PRAGMA user_version=2')
            # Leave the content and docsize tables intact: row IDs still agree.
            segment = db.execute(
                'SELECT min(id) FROM facts_fts_data WHERE id>10'
            ).fetchone()[0]
            self.assertIsNotNone(segment)
            db.execute('DELETE FROM facts_fts_data WHERE id=?', (segment,))
            before = [tuple(r) for r in db.execute('SELECT * FROM facts ORDER BY id')]
        self.p.shutdown()
        return before

    def check_recovery(self, version):
        old = self.save('Cobalt color rose', key='cobalt.color')
        current = self.save('Cobalt color jade', key='cobalt.color', entities=['Sunbird'])
        gone = self.save('Quasar notebook')
        self.p.on_turn_start(1, f'Forget #{gone}')
        self.assertNotIn('error', self.call('forget', id=gone))
        self.open(agent_workspace='other')
        scoped = self.save('Amber console')
        for i in range(10):
            self.save(f'Sample {i}')
        before = self.damage_index(version)
        self.open()
        db = self.p._conn
        self.assertEqual([tuple(r) for r in db.execute('SELECT * FROM facts ORDER BY id')], before)
        self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        db.execute("INSERT INTO facts_fts(facts_fts) VALUES('integrity-check')")
        db.commit()
        indexed = {r[0] for r in db.execute('SELECT rowid FROM facts_fts')}
        self.assertEqual(indexed, {r[0] for r in db.execute('SELECT id FROM facts WHERE active=1')})
        self.assertNotIn(old, indexed)
        self.assertNotIn(gone, indexed)
        self.assertIn(scoped, indexed)
        self.assertFalse(self.p.prefetch('Amber console'))
        self.assertIn('jade', self.p.prefetch('Sunbird'))
        self.assertEqual([r['id'] for r in self.call('history', id=current)['results']], [current, old])
        self.save('Orchid keyboard')
        self.p.shutdown()
        self.open(agent_workspace='other')
        self.assertIn('Amber', self.p.prefetch('Amber console'))
        self.assertIn('Orchid', self.p.prefetch('Orchid keyboard'))

    def test_repair_on_upgrade(self):
        self.check_recovery(2)

    def test_refresh_only_updates_outdated_metadata(self):
        current = self.save('Synthetic cobalt notebook')
        stale = self.save('Synthetic amber pencil')
        with self.p._conn as db:
            db.execute('UPDATE facts SET canonical=? WHERE id=?', ('legacy form', stale))
            db.execute('CREATE TABLE refreshed (fid INTEGER)')
            db.execute('CREATE TRIGGER track_refresh AFTER UPDATE OF canonical ON facts '
                       'BEGIN INSERT INTO refreshed VALUES (NEW.id); END')
            db.execute('DELETE FROM facts_fts')
        self.p.shutdown()
        self.open()
        db = self.p._conn
        self.assertEqual([r[0] for r in db.execute('SELECT fid FROM refreshed')], [stale])
        self.assertIn('cobalt', self.p.prefetch('cobalt notebook'))
        self.assertEqual(self.save('Synthetic cobalt notebook'), current)
        self.assertEqual(self.save('Synthetic amber pencil'), stale)
        self.assertEqual(len(self.items()), 2)

    def test_repair_current(self):
        self.check_recovery(3)

    def test_missing_source_is_not_an_empty_store(self):
        self.save('Synthetic record')
        with self.p._conn as db:
            db.execute('DROP TABLE facts')
        self.p.shutdown()
        with self.assertRaises(sqlite3.DatabaseError):
            self.open()
        with sqlite3.connect(self.home / 'aigentx_memory.db') as db:
            self.assertEqual(db.execute('SELECT count(*) FROM facts_fts').fetchone()[0], 1)
        db.close()

    def test_io_failure_rolls_back_and_reports_only_category(self):
        self.save('Synthetic entry')
        before = self.damage_index(2)
        error = sqlite3.OperationalError('synthetic path must not escape')
        error.sqlite_errorname = 'SQLITE_IOERR_WRITE'
        with patch.object(self.p, '_index', side_effect=error):
            with self.assertRaises(sqlite3.OperationalError):
                self.p.initialize('retry', hermes_home=self.home)
        self.assertIsNone(self.p._conn)
        with sqlite3.connect(self.home / 'aigentx_memory.db') as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 2)
            self.assertEqual(db.execute('SELECT * FROM facts ORDER BY id').fetchall(), before)
            self.assertEqual(db.execute('SELECT count(*) FROM facts_fts').fetchone()[0], 1)
            with self.assertRaises(sqlite3.DatabaseError):
                db.execute("INSERT INTO facts_fts(facts_fts) VALUES('integrity-check')")
        db.close()
        for result in (self.call('health'), self.call('remember', text='Sample note')):
            self.assertEqual(result, {'error': 'storage_io_error'})
        self.assertEqual(self.p.health()['error'], 'storage_io_error')
        self.p.initialize('retry', hermes_home=self.home)
        self.assertEqual(self.call('health')['integrity'], 'ok')
        self.p.shutdown()
        self.assertEqual(self.call('health')['error'], 'not_initialized')

    def test_copy_verified_facts_tolerates_corrupt_json_metadata(self):
        fid = self.save('Synthetic note', tags=['alpha'])
        with self.p._conn as db:
            db.execute("UPDATE facts SET tags='not-json', entities='{bad' WHERE id=?", (fid,))
        clean = sqlite3.connect(':memory:')
        self.addCleanup(clean.close)
        self.p._prepare_database(clean)
        clean.row_factory = None
        self.p.shutdown()
        source = sqlite3.connect(self.home / 'aigentx_memory.db')
        self.addCleanup(source.close)
        self.p._copy_verified_facts(source, clean)
        indexed = clean.execute(
            'SELECT rowid FROM facts_fts WHERE rowid=?', (fid,)
        ).fetchone()
        self.assertIsNotNone(indexed)
