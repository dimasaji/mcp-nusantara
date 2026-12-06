import re

with open('lia_engine.py', 'r') as f:
    content = f.read()

old = '''                if category == "biaya":
                    if structured:
                        val = getattr(structured, "biaya", None) or ""
                        if val:
                            content_parts.append(val)
                            if evidence and evidence[0].get("text"):
                                evidence[0]["text"] = evidence[0]["text"] + " " + val
                    else:
                        # service=None: cek apakah ini biaya pengiriman
                        q_low = question.lower()
                        is_shipping_cost = "biaya pengiriman" in q_low
                        print('DEBUG biaya service=None: q_low=%s, is_shipping_cost=%s' % (q_low[:60], is_shipping_cost))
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

new = '''                if category == "biaya":
                    if structured and intent.get("service"):
                        val = getattr(structured, "biaya", None) or ""
                        if val:
                            content_parts.append(val)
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

if old in content:
    print('Found old block, replacing...')
    content = content.replace(old, new)
    with open('lia_engine.py', 'w') as f:
        f.write(content)
    print('Replacement successful!')
else:
    print('Old block NOT found!')
    # Debug: find what's actually there
    import re
    match = re.search(r'if category == "biaya":', content)
    if match:
        print('Found "category == \"biaya\":" at position', match.start())
        print(repr(content[match.start():match.start()+500]))
    else:
        print('category == "biaya" NOT found at all!')
