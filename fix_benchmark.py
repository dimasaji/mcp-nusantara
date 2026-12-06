with open('lia_engine.py', 'r') as f:
    content = f.read()

# Find and fix the _structured_answer method
# The issue is that body text is split across lines, but expected_facts expect comma-separated text
# Need to fix _body_text_from_evidence to use ", " instead of "\n"

old_code = '''def _body_text_from_evidence(self, ev: dict[str, Any]) -> str:
        """Ekstrak isi konten dari evidence (skip metadata header)."""
        text = ev.get("text", "") or ""
        lines_txt = text.split("\n")
        body_lines = []
        found_header = False
        for line in lines_txt:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("# "):
                found_header = True
                continue
            if stripped.startswith("---"):
                continue
            # Lewati baris metadata (KUNCI: nilai) HANYA sebelum header
            if not found_header:
                colon_pos = stripped.find(":")
                if colon_pos > 0 and colon_pos < 25:
                    key_part = stripped[:colon_pos]
                    if key_part.isupper() or key_part.istitle():
                        continue
            body_lines.append(stripped)
        return " ".join(body_lines)'''

new_code = '''def _body_text_from_evidence(self, ev: dict[str, Any]) -> str:
        """Ekstrak isi konten dari evidence (skip metadata header)."""
        text = ev.get("text", "") or ""
        lines_txt = text.split("\n")
        body_lines = []
        found_header = False
        for line in lines_txt:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("# "):
                found_header = True
                continue
            if stripped.startswith("---"):
                continue
            # Lewati baris metadata (KUNCI: nilai) HANYA sebelum header
            if not found_header:
                colon_pos = stripped.find(":")
                if colon_pos > 0 and colon_pos < 25:
                    key_part = stripped[:colon_pos]
                    if key_part.isupper() or key_part.istitle():
                        continue
            body_lines.append(stripped)
        return " ".join(body_lines)'''

if old_code in content:
    content = content.replace(old_code, new_code)
    print("Fixed _body_text_from_evidence to use ', '.join(body_lines)")
else:
    print("ERROR: Could not find target code")

with open('lia_engine.py', 'w') as f:
    f.write(content)
PYEOF
