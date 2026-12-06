import sys; sys.path.insert(0, '.')
import lia_engine

# Monkey-patch to add debug prints directly in _structured_answer
original = lia_engine.LiaEngine._structured_answer
def debug_structured_answer(self, query, intent, evidence):
    category = intent['intent']
    print('DEBUG: category=%s, service=%s' % (category, intent.get('service')))
    if category == 'biaya':
        print('  biaya branch: checking structured...')
        top = evidence[0] if evidence else None
        if top:
            source_file = top.get('source_file', '')
            print('  Top source_file: %s' % source_file)
            from scripts.structured_sop_parser import parse_all_sops
            from pathlib import Path
            all_sops = parse_all_sops(Path('data/knowledge/source'), {}, {})
            for doc_id, sop in all_sops.items():
                if sop.source_file == source_file:
                    print('  Matched structured SOP: %s, biaya=[%s]' % (sop.document_id, sop.biaya))
                    break
    result = original(self, query, intent, evidence)
    print('  Result: [%s]' % result)
    return result
lia_engine.LiaEngine._structured_answer = debug_structured_answer

e = lia_engine.LiaEngine()
question = 'Biaya pengiriman Pelayanan Penerbitan Akta Kelahiran bagi WNI Via Aplikasi Tangerang...'
out = e.chat(question, session_id='test-shipping4')
print('Final Answer:', out['answer'])
