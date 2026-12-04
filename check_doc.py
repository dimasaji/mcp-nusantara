from app.knowledge.engine import KnowledgeEngine

ke = KnowledgeEngine()
doc = ke.document_tools.baca_dokumen('DOC-SHA256-99f19c95d30e73929a26f3ce845f9d4283961f9aec84112870de61c3a2fa4405', None)
print('doc keys:', list(doc.keys()) if doc else None)
fdt = doc.get('full_document_text', doc.get('markdown', ''))
print('full_document_text len:', len(fdt))
print('has_persyaratan in fdt:', 'persyaratan' in fdt.casefold())
blocks = doc.get('blocks', [])
print('blocks count:', len(blocks))
for i, b in enumerate(blocks[:10]):
    content = b.get('content', '')
    btype = b.get('type', '')
    has_p = 'persyaratan' in content.casefold()
    print(f'  block[{i}] type={btype} len={len(content)} has_persyaratan={has_p} preview={content[:60]!r}')
# Also check all blocks for persyaratan
for i, b in enumerate(doc.get('blocks', [])):
    content = b.get('content', '')
    if 'persyaratan' in content.casefold():
        print(f'  FOUND persyaratan in block[{i}] type={b.get("type")} len={len(content)}')
        print(f'    content: {content[:200]}')
        break
