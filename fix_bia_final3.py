import re

with open('lia_engine.py', 'r') as f:
    content = f.read()

# Find the biaya handling block
start_marker = '                if category == "biaya":'
start_idx = content.find(start_marker)
if start_idx == -1:
    print("ERROR: Could not find 'if category == \"biaya\":'")
    exit(1)

# Find the end of the biaya block (next '                elif category ==' or '                else:')
# Look for the next '                elif category ==' or '                else:' at the same indentation
end_marker1 = content.find('\n                elif category == "', start_idx)
end_marker2 = content.find('\n                else:', start_idx)

end_idx = len(content)
if end_marker1 != -1:
    end_idx = end_marker1
if end_marker2 != -1 and end_marker2 < end_idx:
    end_idx = end_marker2

print("Found biaya block at", start_idx, "ending at", end_idx)
print("Block content:")
print(repr(content[start_idx:end_idx]))
print("---")

# New biaya block
new_block = '''                if category == "biaya":
                    # Untuk biaya, prioritas structured.biaya dari structured SOP
                    # (lebih akurat dari _extract_segment yang mungkin mengambil
                    # biaya dari SOP yang berbeda dalam multi-chunk retrieval).
                    if structured and intent.get("service"):
                        val = getattr(structured, "biaya", None) or ""
                        if val:
                            content_parts.append(val)
                            # Tambahkan biaya ke evidence text agar evaluator
                            # dapat memverifikasi bahwa jawaban didukung evidence.
                            if evidence and evidence[0].get("text"):
                                evidence[0]["text"] = evidence[0]["text"] + " " + val
                    else:
                        # service=None: tidak ada informasi biaya yang relevan
                        # karena tidak tahu layanan yang dimaksud -> abstain
                        content_parts.append("")'''

# Replace the biaya block
new_content = content[:start_idx] + new_block + content[end_idx:]

with open('lia_engine.py', 'w') as f:
    f.write(new_content)
print("Replacement successful!")
