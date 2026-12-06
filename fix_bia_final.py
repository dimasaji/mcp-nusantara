import re

with open('lia_engine.py', 'r') as f:
    content = f.read()

# Find the biaya handling block and fix it
# The issue: for biaya questions where service=None, structured.biaya from any SOP is used
# Fix: only use structured.biaya if service is detected; otherwise abstain for shipping questions

old_block = '''                if category == "biaya":
                    if structured:
                        val = getattr(structured, "biaya", None) or ""
                        if val:
                            content_parts.append(val)
                            if evidence and evidence[0].get("text"):
                                evidence[0]["text"] = evidence[0]["text"] + " " + val
                    else:
                        q_low = question.lower()
                        is_shipping_cost = "biaya pengiriman" in q_low
                        print('DEBUG biaya service=None: q_low=%s, is_shipping_cost=%s' % (q_low[:60], is_shipping_cost))
                        if is_shipping_cost:
                            content_parts.append("")
                        else:
                            if structured:
                                val = getattr(structured, "biaya", None) or ""
                                if val:
                                    content_parts.append(val)
                                    if evidence and evidence[0].get("text"):
                                        evidence[0]["text"] = evidence[0]["text"] + " " + val'''

new_block = '''                if category == "biaya":
                    if structured and intent.get("service"):
                        val = getattr(structured, "biaya", None) or ""
                        if val:
                            content_parts.append(val)
                            if evidence and evidence[0].get("text"):
                                evidence[0]["text"] = evidence[0]["text"] + " " + val
                    else:
                        q_low = question.lower()
                        is_shipping_cost = "biaya pengiriman" in q_low
                        if is_shipping_cost:
                            content_parts.append("")
                        else:
                            if structured:
                                val = getattr(structured, "biaya", None) or ""
                                if val:
                                    content_parts.append(val)
                                    if evidence and evidence[0].get("text"):
                                        evidence[0]["text"] = evidence[0]["text"] + " " + val'''

if old_block in content:
    print('Found block, replacing...')
    content = content.replace(old_block, new_block)
    with open('lia_engine.py', 'w') as f:
        f.write(content)
    print('Replacement successful!')
else:
    print('Old block NOT found!')
    # Debug
    import re
    m = re.search(r'if category == "biaya":', content)
    if m:
        pos = m.start()
        print('Found at position', pos)
        print(repr(content[pos:pos+600]))
    else:
        print('category == "biaya" NOT FOUND')
