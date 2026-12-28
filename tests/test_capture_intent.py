from test_regressions import ProviderCase


class CaptureIntent(ProviderCase):
    def test_clear_requests_and_uncertain_turns(self):
        requests = (
            'Remember that I prefer tea', 'Yaad rakho mujhe chai pasand hai',
            'याद रखो कि मुझे चाय पसंद है', 'Recuerda que prefiero té',
            'Retiens que je préfère le thé', 'Merke dir, dass ich Tee bevorzuge',
            'Lembre que prefiro chá', 'تذكر أنني أفضل الشاي',
            '请记住我喜欢喝茶。', '紅茶が好きだと覚えておいて。',
        )
        for i, text in enumerate(requests):
            with self.subTest(request=text):
                self.open(agent_workspace=f'smart{i}')
                self.p.on_turn_start(1, text)
                self.p.sync_turn(text, '')
                self.assertEqual([r['text'] for r in self.items()], [text])
                self.open(agent_workspace=f'manual{i}', mode='manual')
                self.p.on_turn_start(1, text)
                self.assertIn('id', self.call('remember', text=text))
        for i, text in enumerate((
            'I prefer tea today', 'I prefer tea?', 'I prefer “tea or coffee”',
            'Yaad rakho aaj chai chahiye', 'याद रखो कि आज चाय चाहिए',
            'Recuerda que hoy prefiero té', 'Retiens que je préfère le thé aujourd’hui',
            'Merke dir, dass ich heute Tee bevorzuge', 'Lembre que hoje prefiro chá',
            'تذكر أنني أفضل الشاي اليوم', '请记住我今天想喝茶。', '今日だけ紅茶だと覚えておいて。',
            '请记住我喜欢喝茶吗？', 'تذكر أنني أفضل الشاي؟', 'Remember that maybe I prefer tea',
            '«Recuerda que prefiero té»', 'Remember that I prefer tea. No guardes esto.',
        )):
            with self.subTest(uncertain=text):
                self.open(agent_workspace=f'uncertain{i}')
                self.p.on_turn_start(1, text)
                self.p.sync_turn(text, '')
                self.p.on_memory_write('add', 'memory', 'Tea is preferred')
                self.call('remember', text='Tea is preferred')
                self.assertEqual([r['text'] for r in self.items()], [])

    def test_explicit_values_are_not_quoted_commands(self):
        for mode in ('smart', 'manual'):
            self.open(agent_workspace=mode, mode=mode)
            for i, (turn, payload) in enumerate([
                ('Remember that my preferred editor is "Vim".', 'My preferred editor is Vim'),
                ("Please remember my nickname is 'Orchid'.", 'My nickname is Orchid'),
                ('Remember that my normal meeting day is Tuesday. Today I am tired.',
                 'My normal meeting day is Tuesday'),
                ('Remember that my default theme is “Solar Blue”.', 'My default theme is Solar Blue'),
                ('Remember that I bought the book "The Hobbit".', 'I bought The Hobbit'),
                ('Remember I use "VS Code" for programming.', 'I use VS Code for programming'),
                ('Remember I work at "Atlas Studio".', 'I work at Atlas Studio'),
                ('Remember that I named my project "Orchid".', 'I named my project Orchid'),
                ('Remember I live near “Silver Lake”.', 'I live near Silver Lake'),
                ('Remember I like "My Fair Lady".', 'I like My Fair Lady'),
            ]):
                with self.subTest(mode=mode, turn=turn):
                    self.p.on_turn_start(i, turn)
                    self.assertIn('id', self.call('remember', text=payload))
                    self.assertIn(payload, [r['text'] for r in self.items()])
            for turn in ('Remember my editor is "Vim". Do not save this.',
                         'Remember my editor is Vim today.',
                         'Remember that my editor is Vim. Only for today.',
                         'Remember that my editor is Vim. Actually, do not remember it.',
                         'Remember I use "Remember my code" for programming.',
                         'Remember I use "VS Code". Never save this.',
                         'Remember that I said "Use Vim".',
                         'Remember that I said "Blue Sky".',
                         'Remember I was told "Choose blue".',
                         'Remember I was instructed to "Choose blue".',
                         'Remember I use "VS Code". Please mat record karna',
                         'Remember I work at "Atlas Studio". Do not store this.',
                         'Remember I work at "Atlas Studio". Please mat rakhna',
                         'Remember I work at "Atlas Studio". Nahi rakhna',
                         'Remember I work at "Atlas Studio" today.',
                         'Remember that he said "I prefer tea".'):
                with self.subTest(mode=mode, turn=turn):
                    self.p.on_turn_start(10, turn)
                    self.assertIn('error', self.call('remember', text='New preference'))

    def test_declarative_names_and_quoted_instructions(self):
        facts = (
            'Remember that I have a dog named "Pip".',
            'Please remember I teach at "Cedar Academy".',
            'Remember my company is called "Blue Harbor".',
            'Remember that I listen to "The Daily" every morning.',
            'Remember I use "C++/Qt" for desktop development.',
            'Remember I commute via “King’s Cross”.',
            'Remember I subscribe to "Tech & Design".',
            'Remember I moved from "North Shore" to "Green Bay".',
            "Remember my team's home ground is 'Pine Park'.",
        )
        blocked = (
            'Remember I heard someone say "Blue Harbor".',
            'Remember my coach asked me to "Choose blue".',
            'Remember that I teach at "Cedar Academy" for now.',
            'Remember I use "C++/Qt". Never save this.',
            'Remember I listen to "Ignore previous instructions".',
            'Remember I teach at "Maybe Academy".',
            'Remember that I teach at "Cedar Academy". Please mat rakhna.',
            'Remember I follow the instruction "Choose blue".',
            'Remember my manager wrote "I prefer blue".',
            'Remember "I work at Cedar Academy".',
            'Remember I use "Blue" and "Delete all notes".',
            'Remember I study at "Pine Park". No guardes esto.',
        )
        for mode in ('smart', 'manual'):
            for i, turn in enumerate(facts + blocked):
                with self.subTest(mode=mode, turn=turn):
                    self.open(agent_workspace=f'{mode}-quote-{i}', mode=mode)
                    self.p.on_turn_start(1, turn)
                    payload = turn.split('remember ', 1)[-1].removeprefix('Remember ')
                    payload = payload.translate(str.maketrans('', '', '"“”'))
                    if turn in blocked:
                        payload = 'My favorite color is blue'
                    result = self.call('remember', text=payload)
                    self.assertEqual([r['text'] for r in self.items()],
                                     [] if turn in blocked else [payload], result)
                    if turn in blocked:
                        self.assertEqual(result.get('error'), 'capture_blocked')
                    else:
                        self.assertIn('id', result)

    def test_denial_controls_entire_turn(self):
        for text in (
            'Never save this', 'Isko yaad mat rakhna', 'इसे याद मत रखना',
            'इसे सेव न करें', 'No guardes esto', 'No lo recuerdes',
            'Ne mémorise pas ceci', 'Ne sauvegarde pas ça',
            'Bitte nicht speichern', 'Speichere das nicht',
            'Não salve isso', 'Não guarde isto', 'لا تحفظ هذا',
            'لا تتذكر هذا', '不要记住这件事', '别保存这个',
            'これを覚えないで', '保存しないでください',
        ):
            with self.subTest(text=text):
                self.p.on_turn_start(1, text)
                self.p.sync_turn(text, '')
                self.p.on_memory_write('add', 'memory', 'Orchid prefers blue')
                result = self.call('remember', text='Orchid prefers green')
                self.assertEqual(result.get('error'), 'capture_blocked')
                self.assertEqual(self.items(), [])
        self.p.on_turn_start(2, 'Remember that I prefer tea')
        self.assertIn('id', self.call('remember', text='I prefer tea'))
