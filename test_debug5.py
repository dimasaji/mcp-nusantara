import sys; sys.path.insert(0, '.')
import lia_engine

# Monkey-patch to add debug prints INSIDE _structured_answer
original = lia_engine.LiaEngine._structured_answer
def debug_structured_answer(self, query, intent, evidence):
    print('DEBUG_OUTER: category=%s, service=%s' % (intent.get('intent'), intent.get('service')))
    if evidence:
        print('DEBUG_OUTER: top evidence doc_id=%s, source_file=%s' % (evidence[0].get('document_id'), evidence[0].get('source_file')))
    result = original(self, query, intent, evidence)
    print('DEBUG_OUTER: result=[%s]' % result)
    return result
lia_engine.LiaEngine._structured_answer = debug_structured_answer

e = lia_engine.LiaEngine()
question = 'Biaya pengiriman Pelayanan Penerbitan Akta Kelahiran bagi WNI Via Aplikasi Tangerang...'
out = e.chat(question, session_id='test-shipping5')
print('FINAL ANSWER: [%s]' % out['answer'])
