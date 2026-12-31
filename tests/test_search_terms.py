from test_regressions import ProviderCase


class SearchTerms(ProviderCase):
    def test_spelling_variants_after_reopen(self):
        for i, (saved, query) in enumerate((
            ("favourite colour", "pasandida rang favorite color"),
            ("favorite color", "favourite colour"),
        )):
            with self.subTest(saved=saved):
                self.open(agent_workspace=str(i))
                text = f"User's {saved} is purple (jamuni)."
                fid = self.save(text, key="user.colour")
                self.save("User's favourite breakfast is toast.")
                self.p.shutdown()
                self.open(agent_workspace=str(i))
                hits = self.call("recall", query=query)["results"]
                self.assertEqual([h["id"] for h in hits], [fid])
                self.assertEqual((hits[0]["id"], hits[0]["text"]), (fid, text))
                self.assertEqual(hits[0]["key"], "user.colour")
                block = self.p.prefetch(query)
                self.assertIn(text, block)
                self.assertNotIn("toast", block)
                self.assertNotIn("jamuni", self.p.prefetch("colorado hiking trails"))

    def test_han_whole_pairs_keep_lexical_particles(self):
        text = "网吧 酒吧"
        fid = self.save(text)
        compound = "网吧老板 酒吧经理"
        self.save(compound)
        for query in (text, "网吧", "酒吧"):
            with self.subTest(query=query, mode="recall"):
                hits = self.call("recall", query=query)["results"]
                self.assertEqual([r["id"] for r in hits], [fid])
            with self.subTest(query=query, mode="prefetch"):
                block = self.p.prefetch(query)
                self.assertIn(text, block)
                self.assertNotIn(compound, block)

    def test_han_multiple_particles_use_same_boundaries_as_single_pairs(self):
        text = "我喜欢红色 喜欢蓝色"
        fid = self.save(text)
        self.save("深红色调 淡蓝色调")
        for query in ("红色吗", "蓝色呢", "红色吗 蓝色呢", "我喜欢红色吗 喜欢蓝色呢"):
            with self.subTest(query=query):
                self.assertEqual([r["id"] for r in self.call("recall", query=query)["results"]], [fid])
                block = self.p.prefetch(query)
                self.assertIn(text, block)
                self.assertNotIn("深红色调", block)

    def test_search_variants_preserve_distinctions(self):
        for num, (text, query) in enumerate([
            ('Je préfère les épinards.', 'epinards'),
            ('أحب القَهْوَة', 'القهوة'),
            ('मुझे दफ़्तर जाना है', 'दफ्तर'),
            ('Naashte mein chai', 'nashte'),
        ]):
            with self.subTest(text=text):
                self.open(agent_workspace=f'case{num}')
                fid = self.save(text)
                hits = self.call('recall', query=query)['results']
                self.assertEqual([(r['id'], r['text']) for r in hits], [(fid, text)])
                self.assertIn(text, self.p.prefetch(query))
        self.open(agent_workspace='distinct')
        self.save('कला')
        self.save('Éclair92')
        self.save('nahi')
        for query in ('किला', 'eclair92', 'Éclair93', 'haan'):
            self.assertFalse(self.call('recall', query=query)['results'])

    def test_common_time_and_modal_fragments_are_not_evidence(self):
        for i, (text, query) in enumerate([
            ('我今天骑自行车去上班。', '今天的天气怎么样？'),
            ('毎日お茶を飲む必要があります。', '設定を変更する必要がありますか？'),
            ('明天我会去办公室。', '明天的温度是多少？'),
            ('我每天喝茶。', '每天需要运动多久？'),
            ('毎日コーヒーを飲みます。', '毎日の予定は？'),
            ('最近我经常坐车。', '最近我买了什么？'),
            ('我现在可以喝茶。', '现在可以关灯吗？'),
            ('我想要在早上喝茶。', '我想要买一台电脑。'),
            ('我希望早餐喝薄荷茶。', '我希望学习编程。'),
            ('我打算周末骑车。', '我打算购买电脑。'),
            ('我想知道哪个茶好。', '我想知道怎样设置键盘。'),
            ('我认为喝茶很好。', '我认为蓝色合适。'),
            ('我决定早上喝茶。', '我决定买一台电脑。'),
            ('我感觉早上喝茶很舒服。', '我感觉电脑太慢该怎么办？'),
            ('我建议大家去骑车。', '我建议更换键盘。'),
            ('我提议周末爬山。', '我提议换手机。'),
            ('他坚信绿茶有益。', '他坚信电脑坏了。'),
            ('星期五我喝茶。', '星期二去哪里？'),
            ('日本語を勉強する。', '日本海の水温は？'),
        ]):
            with self.subTest(query=query):
                self.open(agent_workspace=f'negative{i}')
                self.save(text)
                results = self.call('recall', query=query)['results']
                self.assertEqual(([r['id'] for r in results], self.p.prefetch(query)), ([], ''))

    def test_generic_pair_is_not_enough_for_context(self):
        self.save('我喜欢骑自行车去办公室。')
        self.assertFalse(self.p.prefetch('我喜欢哪种电脑？'))

    def test_contiguous_han_pairs_after_legacy_reopen(self):
        old = self.save('以前は職場までバスで通った。', key='work.travel')
        text = '職場には自転車で通うのが好きです。'
        current = self.save(text, key='work.travel')
        other = self.save('我早餐喜欢喝薄荷茶。')
        self.save('職  場 and 早-餐 are not adjacent')
        with self.p._conn as db:
            db.execute('UPDATE facts_fts SET body=(SELECT text FROM facts WHERE id=facts_fts.rowid)')
            db.execute('PRAGMA user_version=3')
        self.p.shutdown()
        self.open()
        for query, fid in [('職場までどうやって通う？', current), ('我早餐喝什么茶？', other)]:
            with self.subTest(query=query):
                hits = self.call('recall', query=query)['results']
                self.assertEqual([r['id'] for r in hits], [fid])
                self.assertIn(f'- #{fid} ', self.p.prefetch(query))
        self.assertEqual(next(r['text'] for r in self.items() if r['id'] == current), text)
        self.assertIsNone(self.p._conn.execute('SELECT 1 FROM facts_fts WHERE rowid=?', (old,)).fetchone())
        self.assertEqual(self.p._conn.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def test_cjk_sentences_with_digits_index_han_pairs(self):
        cases = [
            ('2026年会議は東京です', ('東京',)),
            ('2026年の会議は東京です', ('会議', '東京')),
            ('私は3月に京都へ行きます', ('京都',)),
            ('私は12時に昼食を食べます', ('昼食',)),
        ]
        for i, (text, queries) in enumerate(cases):
            self.open(agent_workspace=f'cjk-digit-{i}')
            fid = self.save(text)
            for query in queries:
                with self.subTest(text=text, query=query):
                    hits = self.call('recall', query=query)['results']
                    self.assertEqual([r['id'] for r in hits], [fid])
                    self.assertIn(text, self.p.prefetch(query))
        self.open(agent_workspace='cjk-digit-distinct')
        self.save('Éclair92')
        self.assertFalse(self.call('recall', query='eclair92')['results'])
        self.assertFalse(self.call('recall', query='Éclair93')['results'])

    def test_index_expands_search_variants_for_tags_and_entities(self):
        fid_tag = self.save('Morning menu', tags=['naashte'])
        fid_ent = self.save('Office address', entities=['daftaar'])
        self.assertEqual([r['id'] for r in self.call('recall', query='nashte')['results']], [fid_tag])
        self.assertEqual([r['id'] for r in self.call('recall', query='daftar')['results']], [fid_ent])

    def test_existing_v4_rows_refresh_on_reopen_without_touching_retired(self):
        cjk = self.save('2026年の会議は東京です')
        tag = self.save('Morning menu', tags=['naashte'])
        gone = self.save('2026年の古い東京メモ')
        self.p.on_turn_start(1, f'Forget #{gone}')
        self.assertTrue(self.call('forget', id=gone).get('forgotten'))
        # Simulate an existing v4 index written by base 799fa05 (without new terms).
        with self.p._conn as db:
            db.execute("UPDATE facts_fts SET body='2026年の会議は東京です' WHERE rowid=?", (cjk,))
            db.execute("UPDATE facts_fts SET body='Morning menu naashte' WHERE rowid=?", (tag,))
            db.execute('PRAGMA user_version=4')
            before = [tuple(r) for r in db.execute('SELECT * FROM facts ORDER BY id')]
        self.p.shutdown()
        self.open()
        self.assertEqual(self.p._conn.execute('PRAGMA user_version').fetchone()[0], 4)
        self.assertEqual(
            [tuple(r) for r in self.p._conn.execute('SELECT * FROM facts ORDER BY id')],
            before,
        )
        self.assertEqual([r['id'] for r in self.call('recall', query='東京')['results']], [cjk])
        self.assertIn('東京', self.p.prefetch('東京'))
        self.assertEqual([r['id'] for r in self.call('recall', query='nashte')['results']], [tag])
        self.assertIsNone(
            self.p._conn.execute('SELECT 1 FROM facts_fts WHERE rowid=?', (gone,)).fetchone()
        )

    def test_multiple_distinct_two_char_han_words_match(self):
        text = '朝食は紅茶が好きです。'
        fid = self.save(text)
        for query in ('朝食', '紅茶', '朝食 紅茶', '朝食と紅茶'):
            with self.subTest(query=query):
                hits = self.call('recall', query=query)['results']
                self.assertEqual([r['id'] for r in hits], [fid])
                self.assertIn(text, self.p.prefetch(query))
        self.open(agent_workspace='han-prefix-negative')
        self.save('東京電力会社の料金です。')
        self.assertFalse(self.call('recall', query='東京電力設備')['results'])

    def test_han_pair_matches_next_to_stripped_filler_and_question_particle(self):
        fid = self.save('我喜欢红色')
        for query in ('红色', '我喜欢红色吗'):
            with self.subTest(query=query):
                hits = self.call('recall', query=query)['results']
                self.assertEqual([r['id'] for r in hits], [fid])
                self.assertIn('我喜欢红色', self.p.prefetch(query))

    def test_multilingual_variants_russian_arabic_hinglish(self):
        for i, (text, query) in enumerate([
            ('Я предпочитаю зелёный чай', 'зеленый'),
            ('أفضل الشاي الأخضر', 'الاخضر'),
            ('Mera naashta poha hai', 'nashta'),
        ]):
            with self.subTest(text=text, query=query):
                self.open(agent_workspace=f'var-{i}')
                fid = self.save(text)
                hits = self.call('recall', query=query)['results']
                self.assertEqual([r['id'] for r in hits], [fid])
                self.assertIn(text, self.p.prefetch(query))

    def test_auto_recall_does_not_drop_facts_on_weak_topic_words(self):
        self.save('I prefer Python over Go for CLI tools', entities=['Python'])
        self.save('Atlas uses PostgreSQL for billing', entities=['Atlas'])
        self.save('I prefer spaces over tabs in code')
        for query, expected in [
            ('How should I start my Python CLI project?', 'Python over Go'),
            ('I have 2 hours to debug Atlas billing', 'PostgreSQL for billing'),
            ('On Monday I will refactor Atlas billing', 'PostgreSQL for billing'),
            ("Let's stop using tabs in code", 'spaces over tabs'),
            ('What is the risk of switching Atlas to Postgres?', 'PostgreSQL for billing'),
        ]:
            with self.subTest(query=query):
                self.assertIn(expected, self.p.prefetch(query))
