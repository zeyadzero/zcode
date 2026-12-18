"""Row 445: a credential in a generated file is generated, not written in the template.

Two generators shipped a database password written in the code (`app`, then `secret`), and the
Django project template shipped a fixed SECRET_KEY. A password every copy of a template shares
is a password the user has published; a Django key every generated project shares lets anyone
with one generated project forge sessions on another.

A template marks the places a credential goes with one of the tokens below, and the writer runs
the text through render() as it writes the file:

    ${GEN_DB_PASSWORD}   a database password
    ${GEN_SECRET_KEY}    a framework secret key

Values that must not be generated (a CI secret reference, for example) stay as they are and are
not one of these tokens.
"""
import secrets

TOKENS = ("${GEN_DB_PASSWORD}", "${GEN_SECRET_KEY}")


def render(text):
    """Replace the credential tokens in a template body with fresh random values."""
    if not text:
        return text
    if "${GEN_DB_PASSWORD}" in text:
        text = text.replace("${GEN_DB_PASSWORD}", secrets.token_urlsafe(24))
    if "${GEN_SECRET_KEY}" in text:
        text = text.replace("${GEN_SECRET_KEY}", secrets.token_urlsafe(50))
    return text
