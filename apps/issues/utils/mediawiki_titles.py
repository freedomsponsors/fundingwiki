"""Title formatting shared by Django URLs and MediaWiki page titles."""
import re
import unicodedata


def canonical_title(title):
    title = unicodedata.normalize('NFC', title or '')
    title = re.sub(r'[\s_]+', ' ', title).strip()
    return title[:1].upper() + title[1:] if title else title


def title_key(title):
    return canonical_title(title)
