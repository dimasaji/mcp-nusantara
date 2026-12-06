import sys; sys.path.insert(0, '.')
import lia_engine

# Monkey-patch to debug
original = lia_engine.LiaEngine._structured_answer
def debug_structured_answer(self, query, intent, evidence):
    print('DEBUG: category=%s, service=%s, evidence_count=%d' % (intent['intent'], intent.get('service'), len(evidence) if evidence else 0))
    if evidence:
        print('  Top evidence: doc_id=%s, source_file=%s' % (evidence[0].get('document_id'), evidence[0].get('source_file')))
    result = original(self, query, intent, evidence)
    print('  _structured_answer result: [%s]' % result)
    return result
lia_engine.LiaEngine._structured_answer = debug_structured_answer

e = lia_engine.LiaEngine()
question = 'Biaya pengiriman Pelayanan Penerbitan Akta Kelahiran bagi WNI Via Aplikasi Tangerang...'
out = e.chat(question, session_id='test-shipping3')
print('Final Answer:', out['answer'])
