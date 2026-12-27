import sqlite3

from test_regressions import ProviderCase


class Lifecycle(ProviderCase):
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
        for result in (self.call('health'), self.call('remember', text='Synthetic')):
            self.assertEqual(result, {'error': 'database_corrupt'})
        self.assertEqual(path.read_bytes(), short)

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
