import sys; sys.path.insert(0, '.')
import lia_engine
e = lia_engine.LiaEngine()
# Test a shipping cost question
question = 'Biaya pengiriman Pelayanan Penerbitan Akta Kelahiran bagi WNI Via Aplikasi Tangerang...'
out = e.chat(question, session_id='test-shipping')
print('Q:', question[:60])
print('Intent:', out['intent']['intent'], ', service=', out['intent']['service'])
print('Answer:', out['answer'][:100])
print('Expected: Maaf, informasi biaya pengiriman... tidak tersedia...')
print('Match abstention:', 'tidak tersedia' in out['answer'] or 'tidak ada informasi' in out['answer'])
