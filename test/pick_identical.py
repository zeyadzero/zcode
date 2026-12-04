import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.i18n import pick
assert pick("Hooks | Hooks", "en") == "Hooks" and pick("Hooks | Hooks", "ar") == "Hooks"
assert pick("Save | حفظ", "ar") == "حفظ" and pick("Save | حفظ", "en") == "Save"
assert pick("a | b", "en") == "a | b"
print("OK")
