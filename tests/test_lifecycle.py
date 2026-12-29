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

    def test_redacted_partial_secrets_are_blocked_and_ellipses_allowed(self):
        blocked = (
            'Remember my synthetic test OpenAI key is sk-pro...1234',
            'Remember my Anthropic key is sk-ant...mnop',
            'Remember my AWS key is AKIAIO...MPLE',
            'Remember my Stripe key is sk_liv...ijkl',
            'Remember my Stripe key is sk_tes...ijkl',
            'Remember my Stripe key is rk_liv...ijkl',
            'Remember my github key is ghp_12...mnop',
            'Remember my github key is github...lmno',
            'Remember my RetainDB key is retain...1234',
            'Remember sk-pro...1234',
            'Remember sk_liv...1234',
            'Remember sk_tes...1234',
            'Remember rk_liv...1234',
            'Remember github...lmno',
            'Remember retain...1234',
            'Remember retain...abcd',
            'Remember Bearer [redacted]',
            'Remember Bearer ***',
            'Remember Bearer abcdef...1234',
            'Remember Authorization: Bearer abcdef...1234',
            'Remember Authorization: Basic dXNlcj...Nzg=',
            'Remember eyJhbG...7890',
            'Remember GOCSPX...1234',
            'Remember my OpenAI key is ***',
            'Remember my AWS key is [redacted]',
        )
        for i, text in enumerate(blocked):
            with self.subTest(blocked=text):
                self.open(agent_workspace=f'redacted-{i}')
                self.p.on_turn_start(1, text)
                self.p.sync_turn(text, 'Not saved.', session_id='one')
                self.assertEqual(self.call('remember', text=text).get('error'), 'capture_blocked')
                self.assertEqual(self.items(), [])
        allowed = (
            'Remember my app shows loading...done',
            'Remember my quote is To be... or not to be',
            'Remember my desk-lamp...works fine',
            'Remember I check github... and gitlab daily',
            'Remember we retain... for 7 days',
        )
        for i, text in enumerate(allowed):
            with self.subTest(allowed=text):
                self.open(agent_workspace=f'ellipsis-{i}')
                self.p.on_turn_start(1, text)
                self.assertIn('id', self.call('remember', text=text))

    def test_mid_turn_compression_preserves_turn_state(self):
        # Denied turn must stay blocked after compression.
        self.p.on_turn_start(1, 'Do not save this: purple hats')
        self.p.on_session_switch('one', parent_session_id='one', reset=False, reason='compression')
        self.assertEqual(self.call('remember', text='User likes purple hats').get('error'), 'capture_blocked')
        self.assertEqual(self.items(), [])

        # Authorized forget must remain authorized after compression.
        self.p.on_turn_start(2, 'Remember mango preference')
        fid = self.call('remember', text='User likes mango')['id']
        self.p.on_turn_start(3, f'Forget #{fid}')
        self.p.on_session_switch('one', parent_session_id='one', reset=False, reason='compression')
        self.assertTrue(self.call('forget', id=fid).get('forgotten'))

        # Manual-mode explicit save must stay authorized after compression.
        self.open(agent_workspace='manual-compress', mode='manual')
        self.p.on_turn_start(1, 'Remember I prefer cedar')
        self.p.on_session_switch('one', parent_session_id='one', reset=False, reason='compression')
        self.assertIn('id', self.call('remember', text='User prefers cedar'))

        # Real session reset still clears turn authorization.
        self.p.on_turn_start(2, 'Remember I prefer oak')
        self.p.on_session_switch('two', parent_session_id='one', reset=True, reason='new_session')
        self.assertEqual(self.call('remember', text='User prefers oak').get('error'), 'capture_blocked')

    def test_rewind_clears_seen_turn_keys_for_host_sync(self):
        import threading

        self.p.on_turn_start(1, 'I prefer teal notebooks')
        self.p.on_session_switch('one', rewound=True)
        self.p.on_turn_start(1, 'I prefer teal notebooks')
        t = threading.Thread(
            target=lambda: self.p.sync_turn('I prefer teal notebooks', '', session_id='one')
        )
        t.start()
        t.join()
        self.assertEqual([r['text'] for r in self.items()], ['I prefer teal notebooks'])
