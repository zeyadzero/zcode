Bundled pure-Python dependencies (so a single "apt install" of Z Code needs no pip):
database drivers (python-tds, pg8000+scramp, PyMySQL, pymongo+dnspython, redis, pymemcache, pika),
debugpy (Python debugger adapter), python-lsp-server + jedi/parso/pluggy (Python language server),
black (formatter), pyflakes/pycodestyle/mccabe. Each keeps its own license inside its dist-info folder
(MIT / BSD / Apache-2.0 / EPL-2.0). Compiled extension modules were removed: everything runs as pure Python.
