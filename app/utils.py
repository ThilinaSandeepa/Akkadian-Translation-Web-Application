
try:
    import ftfy
except ImportError:
    ftfy = None
import unicodedata
import re

def fix_mojibake(text: str) -> str:
    """
    Repair text that has been corrupted by encoding issues.
    Prioritizes ftfy if available, otherwise uses heuristics for common Akkadian/UTF-8 corruptions.
    """
    if not text:
        return ""

    # 1. Try ftfy if available (it handles many edge cases)
    if ftfy:
        try:
            fixed = ftfy.fix_text(text)
            # If ftfy made a change, trust it, but continue to normalization
            if fixed != text:
                text = fixed
        except Exception:
            pass

    # 2. Manual Heuristics for cases where ftfy might be missing or conservative
    # Common pattern: UTF-8 bytes interpreted as Windows-1252/Latin-1
    # AND potentially normalized (e.g. NBSP \xa0 becoming space \x20)
    
    # Check for "Ã" which is the start byte for common accented characters (à, á, í, etc.)
    if "Ã" in text or "Å" in text or "â" in text:
        # Attempt strict repair first
        try:
            # specifically check for Windows-1252 which is more common than Latin-1 for these corruptions
            fixed = text.encode('cp1252').decode('utf-8')
            if len(fixed) < len(text) and "Ã" not in fixed:
                text = fixed
        except (UnicodeEncodeError, UnicodeDecodeError):
            # Fallback: Manual replacements for probable Akkadian vowels
            # à = \xc3\xa0 -> Ã + NBSP. Normalized often to Ã + space
            text = text.replace("Ã ", "à")  # If NBSP became space
            text = text.replace("Ã\xa0", "à") # Actual NBSP
            
            # í = \xc3\xad -> Ã + soft hyphen (\xad). Normalized often to Ã + hyphen
            text = text.replace("Ã-", "í-")
            text = text.replace("Ã\xad", "í")
            
            # á = \xc3\xa1 -> Ã + ¡
            text = text.replace("Ã¡", "á")

            # é = \xc3\xa9 -> Ã + ©
            text = text.replace("Ã©", "é")
            
            # ù = \xc3\xb9 -> Ã + ¹
            text = text.replace("Ã¹", "ù")
            
            # ú = \xc3\xba -> Ã + º
            text = text.replace("Ãº", "ú")
            
            # â = \xc3\xa2 -> Ã + ¢
            text = text.replace("Ã¢", "â")
            
            # ê = \xc3\xaa -> Ã + ª
            text = text.replace("Ãª", "ê")
            
            # î = \xc3\xae -> Ã + ®
            text = text.replace("Ã®", "î")

            # š = \xc5\xa1 -> Å + ¡
            text = text.replace("Å¡", "š")
            
            # Š = \xc5\xa0 -> Å + NBSP
            text = text.replace("Å ", "Š")
            text = text.replace("Å\xa0", "Š")
            
            # Common punctuation mojibake
            # … = \xe2\x80\xa6 -> â€¦
            text = text.replace("â€¦", "…")
            # ’ = \xe2\x80\x99 -> â€™
            text = text.replace("â€™", "’")

    # 3. Normalize Unicode
    text = unicodedata.normalize("NFC", text)
        
    return text
