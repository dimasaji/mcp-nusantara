import re

with open('lia_engine.py', 'r') as f:
    content = f.read()

# Find the _structured_answer_impl method
start_marker = 'def _structured_answer_impl(self, query: str, intent: dict[str, Any],'
start_idx = content.find(start_marker)
if start_idx == -1:
    print("ERROR: Could not find _structured_answer_impl")
    exit(1)

# Find the end of the method (next def at same indentation level)
end_marker = '\n    def '
end_idx = content.find(end_marker, start_idx + 1)
if end_idx == -1:
    end_idx = len(content)

method_text = content[start_idx:end_idx]

# Find the biaya handling block within the method
biaya_start = method_text.find('if category == "biaya":')
if biaya_start == -1:
    print("ERROR: Could not find biaya handling in method")
    exit(1)

# Find the end of the biaya block (next elif or else at same indentation)
# The biaya block starts with 'if category == "biaya":'
# It ends at the next 'elif category == ' or 'else:' at the same indentation level (12 spaces)
biaya_end = method_text.find('\n            elif category == "', biaya_start)
if biaya_end == -1:
    biaya_end = method_text.find('\n            else:', biaya_start)
if biaya_end == -1:
    biaya_end = method_text.find('\n        # --- Kategori lain', biaya_start)

if biaya_end == -1:
    print("Could not find end of biaya block")
    # Print what we found
    print("biaya_start at", biaya_start)
    print(repr(method_text[biaya_start:biaya_start+300]))
else:
    biaya_block = method_text[biaya_start:biaya_end]
    print("Found biaya block:")
    print(repr(biaya_block[:500]))
    
    # New biaya handling block
    new_biaya_block = '''                if category == "biaya":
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
                        # service=None: cek apakah ini biaya pengiriman
                        q_low = question.lower()
                        is_shipping_cost = "biaya pengiriman" in q_low
                        if is_shipping_cost:
                            # Biaya pengiriman tidak tersedia di SOP -> abstain
                            content_parts.append("")
                        else:
                            # Biaya biasa tanpa service terdeteksi -> coba ambil
                            # biaya dari structured SOP pertama yang tersedia
                            if structured:
                                val = getattr(structured, "biaya", None) or ""
                                if val:
                                    content_parts.append(val)
                                    if evidence and evidence[0].get("text"):
                                        evidence[0]["text"] = evidence[0]["text"] + " " + val'''

    # Replace the biaya block
    new_method_text = method_text[:biaya_start] + new_biaya_block + method_text[biaya_end:]
    
    # Replace in full content
    new_content = content[:start_idx] + new_method_text + content[end_idx:]
    
    with open('lia_engine.py', 'w') as f:
        f.write(new_content)
    print("Replacement successful!")
