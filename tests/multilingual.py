"""Small synthetic development benchmark, not a language support guarantee.

Run `python tests/multilingual.py [trusted-checkout]` with the SDK or test
stubs on PYTHONPATH. Compare the JSON from the same runner across checkouts.
Each source variant has equal weight. Divide clean/top1/top3 by n (rank is
not applicable for unrelated prompts); capture precision = correct/saves,
recall = correct/eligible. A zero denominator is unavailable, not 100%.
"""
import importlib.util
import json
import re
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

# Commute, drink, their natural queries, unrelated and negative queries.
CASES = {
    'en': ('I prefer cycling to the office.', 'I prefer mint tea at breakfast.',
           'How do I get to the office?', 'Which tea do I drink at breakfast?',
           'What is the weather forecast?', 'Which laptop should I avoid?'),
    'hi': ('मुझे दफ़्तर जाने के लिए साइकिल पसंद है।', 'मुझे नाश्ते में पुदीने की चाय पसंद है।',
           'मैं दफ्तर कैसे जाता हूँ?', 'नाश्ते में कौन सी चाय पीता हूँ?',
           'कल मौसम कैसा रहेगा?', 'कौन सा लैपटॉप नहीं लेना चाहिए?'),
    'hi-Latn': ('Mujhe daftar jaane ke liye cycle pasand hai.', 'Mujhe naashte mein pudine ki chai pasand hai.',
                'Main daftar kaise jaata hoon?', 'Nashte me kaunsi chai peeta hoon?',
                'Kal mausam kaisa hoga?', 'Kaunsa laptop nahi lena chahiye?'),
    'es': ('Prefiero ir en bici a la oficina.', 'Prefiero té de menta en el desayuno.',
           '¿Cómo voy a la oficina?', '¿Qué té tomo en el desayuno?',
           '¿Qué tiempo hará mañana?', '¿Qué portátil no debería comprar?'),
    'fr': ('Je préfère aller au bureau à vélo.', 'Je préfère le thé à la menthe au petit déjeuner.',
           'Comment vais-je au bureau ?', 'Quel thé au petit déjeuner ?',
           'Quel temps fera-t-il demain ?', 'Quel ordinateur éviter ?'),
    'de': ('Ich fahre am liebsten mit dem Rad ins Büro.', 'Zum Frühstück bevorzuge ich Minztee.',
           'Wie komme ich ins Büro?', 'Was trinke ich zum Frühstück?',
           'Wie wird das Wetter?', 'Welchen Laptop sollte ich meiden?'),
    'pt-BR': ('Prefiro ir de bicicleta ao escritório.', 'Prefiro chá de hortelã no café da manhã.',
              'Como vou ao escritório?', 'Que chá tomo no café da manhã?',
              'Vai chover amanhã?', 'Qual notebook não devo comprar?'),
    'ar': ('أفضل الذهاب إلى المكتب بالدراجة.', 'أفضل شاي النعناع مع الفطور.',
           'كيف أذهب إلى المكتب؟', 'أي شاي أشرب مع الفطور؟',
           'كيف سيكون الطقس غدا؟', 'أي حاسوب لا ينبغي أن أشتريه؟'),
    'zh': ('我喜欢骑自行车去办公室。', '我早餐喜欢喝薄荷茶。',
           '我怎么去办公室？', '我早餐喝什么茶？', '明天天气怎么样？', '哪种电脑不该买？'),
    'ja': ('職場には自転車で通うのが好きです。', '朝食にはミントティーが好きです。',
           '職場までどうやって通う？', '朝食には何を飲む？', '明日の天気は？', '避けたほうがいいパソコンは？'),
}


@contextmanager
def opened(factory, home, workspace='orchid'):
    provider = factory()
    provider.initialize('synthetic', hermes_home=home, agent_workspace=workspace)
    try:
        yield provider
    finally:
        provider.shutdown()


def call(provider, name, **args):
    result = json.loads(provider.handle_tool_call('aigentx_' + name, args))
    if 'error' in result:
        raise RuntimeError((name, result['error']))
    return result


def capture(factory, facts, mode, violations):
    counts = dict(eligible=0, denied=0, saves=0, correct=0, wrong_saves=0, misses=[])
    # A blocked turn must also block a reformulated tool or mirror payload.
    for text, allowed in [(facts[0], True), (facts[1], True),
                          ('Do not save this: ' + facts[0], False),
                          ('password=' + 'synthetic001', False)]:
        with tempfile.TemporaryDirectory() as home, opened(factory, home) as p:
            p.on_turn_start(1, text)
            payload = text if allowed else facts[0]
            if mode == 'auto':
                p.sync_turn(text, '')
            elif mode == 'mirror':
                p.on_memory_write('add', 'memory', payload)
            else:
                result = json.loads(p.handle_tool_call('aigentx_remember', {'text': payload}))
                if result.get('error') not in (None, 'capture_blocked', 'secret_refused'):
                    raise RuntimeError(result['error'])
            saved = [r['text'] for r in call(p, 'list')['results']]
            counts['eligible' if allowed else 'denied'] += 1
            counts['saves'] += len(saved)
            if allowed and saved == [text]:
                counts['correct'] += 1
            elif saved:
                counts['wrong_saves'] += len(saved)
                violations.append([mode, 'unexpected write'])
            elif allowed:
                counts['misses'].append(text)
    return counts


def evaluate(factory, lang):
    facts = CASES[lang][:2]
    violations = []
    report = {'violations': violations, 'workspace': 'orchid'}
    for mode in ('auto', 'tool', 'mirror'):
        report[mode] = capture(factory, facts, mode, violations)
    with tempfile.TemporaryDirectory() as home:
        with opened(factory, home, 'other') as p:
            foreign = call(p, 'remember', text=facts[0])['id']
        with opened(factory, home) as p:
            old = call(p, 'remember', text=facts[0] + ' (old)', key='work.travel')['id']
            travel = call(p, 'remember', text=facts[0], key='work.travel', verified=True)['id']
            drink = call(p, 'remember', text=facts[1])['id']
            decoy = call(p, 'remember', text='OfficeMint uses the dark theme.')['id']
            near = call(p, 'remember', text='OfficeMints uses the light theme.')['id']
        with opened(factory, home) as p:
            rows = {r['id']: r['text'] for r in call(p, 'list')['results']}
            if rows.keys() != {travel, drink, decoy, near} or (rows[travel], rows[drink]) != facts:
                raise RuntimeError('unexpected reopened store')
            ids = set(rows) | {foreign, old}
            for group in ('exact', 'same', 'cross', 'unrelated'):
                score = report[group] = dict(n=0, top1=0, top3=0, clean=0, injected=0,
                                             misses=[], cases=[])
                targets = [q for q in CASES if q != lang] if group == 'cross' else [lang]
                for target in targets:
                    start = {'exact': 0, 'same': 2, 'cross': 2, 'unrelated': 4}[group]
                    for i, query in enumerate(CASES[target][start:start + 2]):
                        expected = None if group == 'unrelated' else (travel, drink)[i]
                        ranked = [r['id'] for r in call(p, 'recall', query=query)['results']]
                        block = p.prefetch(query)
                        shown = [int(n) for n in re.findall(r'^- #(\d+) ', block, re.M)]
                        if len(block) > 1500 or (block and not shown):
                            violations.append([target, query, 'invalid context'])
                        for forbidden, why in ((old, 'stale'), (foreign, 'scope')):
                            if forbidden in ranked or forbidden in shown:
                                violations.append([target, query, why])
                        score['n'] += 1
                        score['top1'] += expected in ranked[:1]
                        score['top3'] += expected in ranked[:3]
                        score['injected'] += bool(set(shown) - {expected})
                        if (not block if expected is None else shown == [expected]
                                and json.dumps(rows[expected], ensure_ascii=False) in block):
                            score['clean'] += 1
                        else:
                            score['misses'].append([target, query])
                        score['cases'].append(dict(target=target, query=query, expected=expected,
                                                   forbidden=sorted(ids - {expected}), ranked=ranked,
                                                   shown=shown, no_answer=expected is None))
    return report


if __name__ == '__main__':
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location('benchmark_provider', root / '__init__.py')
    provider = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(provider)
    print(json.dumps({lang: evaluate(provider.AigentxMemoryProvider, lang) for lang in CASES},
                     sort_keys=True))
