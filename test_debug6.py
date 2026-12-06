import sys; sys.path.insert(0, '.')
import lia_engine

# Full debug: patch _structured_answer with full tracing
original = lia_engine.LiaEngine._structured_answer
def debug_sa(self, query, intent, evidence):
    print('=== FULL DEBUG _structured_answer ===')
    print('  question=%r' % question[:100])
    print('  intent=%r' % intent)
    print('  evidence_count=%d' % (len(evidence) if evidence else 0))
    if evidence:
        for i, e in enumerate(evidence[:3]):
            print('    evidence[%d]: doc_id=%s, source_file=%s, text=%r' % (i, e.get('document_id'), e.get('source_file'), e.get('text', '')[:60]))
    result = original(self, query, intent, evidence)
    print('  RESULT: [%s]' % result)
    return result
lia_engine.LiaEngine._structured_answer = debug_sa

e = lia_engine.LiaEngine()
question = 'Biaya pengiriman Pelayanan Penerbitan Akta Kelahiran bagi WNI Via Aplikasi Tangerang...'
out = e.chat(question, session_id='test-debug6')
print('FINAL: [%s]' % out['answer'])
