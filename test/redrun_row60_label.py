"""Row 60 red run: a label that 3.92.15 gave an Arabic side to.

It imports the module from the payload it is pointed at (PYTHONPATH), so the two runs read
two different builds, not two copies of the repo. Exit 0 when the label carries Arabic,
1 when it does not.
"""
import inspect
import sys

import zcode.certpanel as m

SRC = inspect.getsource(m)
print("module file:", m.__file__)
needle = "تجربة تجديد بلا تنفيذ"
ok = needle in SRC
print("label 'renew --dry-run' has an Arabic side:", "yes" if ok else "no")
sys.exit(0 if ok else 1)
