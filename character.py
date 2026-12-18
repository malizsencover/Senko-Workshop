"""Generate a name override from the player's own localized PGST packages.

Only the character's name is portable. Never import cooked game data or edit a
script to rename a character. Unknown text formats leave the prior layer intact.
"""
import hashlib
import re
import struct
import unicodedata

MAX_NAME = 16
BOARD = 'SYS_05BTN_BOARD_000'
LANGUAGES = frozenset('ja en zh-hans zh-hant ko fr de pl ru pt-br es es-419 it tr th'.split())
NAME_ERROR = 'Use 1–16 letters or digits. Spaces, apostrophes, dots, hyphens and underscores are allowed.'
FORMAT_ERROR = 'Character names are unavailable for these game files. Check the game version and Workshop cache.'
# IDs, leaf names and SHA-256s of the unmodified input chunks. Only the UI table
# differs between the two supported releases.
TABLES = {
    '86576b83958fc56a00000001': ('DA_LocalizeTextData_UI', ('037de524a5e54b0e47774c85a2ad381edf44020be28e9ea5c5bce563c9f9a6c5', 'ded15fff67b6079591ffbc1d9b583124bc193863b721d65772bce3672c07e632')),
    '4e6657a96c6f96ed00000001': ('DA_LocalizeTextData_Item', ('2c3437a583b50de9439bff886641a14954b5b9d398087e9dc7c132152721431f',)),
    'd86652730a1b7c6000000001': ('DA_LocalizeTextData_DEMO', ('08fa09cfa524acc23701db61444b5f5b5751483efe5010ee930d105499ef7d2d',)),
    '66224bdf6d6579d300000001': ('DA_LocalizeTextData_Trick', ('04931020c35319fcb07e3053171eb11845f9d23acfa43cff2609912e124f23fc',)),
    '7756255b14b17b9500000001': ('DA_LocalizeTextData_Help', ('3a2c3151d1779f599dba849a63ba1df47a60c803cc19479f475ac1eaaab71e4d',)),
    '3ecb230f48b5dc2300000001': ('DA_LocalizeTextData_BarTalk', ('ddcbc6c68c6577ac311d8dda4df35c98251ad2c5e31c6888922964f1e52d8a7e',)),
    '5c455768103bde4c00000001': ('DA_LocalizeTextData_FamRule', ('633c1d4dded881bed7fb7aa6c7aa02a767de1fd213e0c9d129309e5f15158bf4',)),
    '13fcf296fbfa478c00000001': ('DA_LocalizeTextData_Event', ('2257e963c8e6e38f350e4955f15f80353746d71db3d1a5121c73977d7a82ec08',)),
    'ecfc09d6087e5b7800000001': ('DA_SkillItem_0008', ('865d2271a9834d4a7c77729e3e028e57e8cabbd4f942c9e8c4f13909e073b67a',)),
    'a67c60f7a159e81400000001': ('DT_StaffRoll_Ending', ('e291482c6fb918b9fd046049a5d49f915010154ea191a38bbf1d53b632a13f5d',)),
    '3306cd00d892198700000001': ('DT_StaffRoll', ('9e53bffbda511d7d83caf854364aa097ead5ccc344b8175ada20eb419b71d8c6',)),
}


def require(valid, reason=FORMAT_ERROR):
    if not valid:
        raise ValueError(reason)


def clean(value):
    """Validate before using a local name or displaying an incoming one."""
    require(isinstance(value, str) and 0 < len(value) <= MAX_NAME * 4, NAME_ERROR)
    # Only strip ordinary spaces. Newlines and bidi controls are never accepted.
    value = unicodedata.normalize('NFC', value.strip(' '))
    require(1 <= len(value) <= MAX_NAME and '  ' not in value, NAME_ERROR)
    word = False
    has_letter = False
    for ch in value:
        kind = unicodedata.category(ch)
        require(ord(ch) <= 0xffff and not ('\ufe00' <= ch <= '\ufe0f')
                and ch not in '\u034f\u115f\u1160\u3164\uffa0', NAME_ERROR)
        if kind.startswith('L') or kind == 'Nd':
            word = has_letter = True
        elif kind in ('Mn', 'Mc'):
            require(word, NAME_ERROR)
        else:
            require(ch in " .-'’_·・", NAME_ERROR)
            word = False
    require(has_letter, NAME_ERROR)
    return value


def canonical(value):
    require(clean(value) == value, NAME_ERROR)
    return value


def string_field(value, wide=False):
    wide = wide or not value.isascii()
    body = (value + '\0').encode('utf-16le' if wide else 'ascii')
    return struct.pack('<i', -(len(body) // 2) if wide else len(body)) + body


def export_range(data):
    require(44 <= len(data) <= 4 * 1024 * 1024)
    start = struct.unpack_from('<I', data, 4)[0]
    size_at = struct.unpack_from('<I', data, 32)[0] + 8
    require(40 <= size_at <= start - 8 and start < len(data) - 8)
    require(struct.unpack_from('<Q', data, size_at)[0] == len(data) - start - 4)
    return start, size_at


def fields(data):
    """Yield the key, language and exact serialized FString bounds for each cell."""
    start, _ = export_range(data)
    limit = len(data) - 8
    require(data[start:start+2] == b'\x01\x05')
    at = start + 2

    def integer():
        nonlocal at
        require(at + 4 <= limit)
        n = struct.unpack_from('<i', data, at)[0]
        at += 4
        return n

    def read():
        nonlocal at
        pos = at
        n = integer()
        end = at + (n if n >= 0 else -2 * n)
        require(end <= limit)
        text = data[at:end].decode('utf-16le' if n < 0 else 'latin1')
        require(not n or (text.endswith('\0') and '\0' not in text[:-1]))
        at = end
        return pos, end, n < 0, text[:-1] if n else ''

    require(integer() == len(LANGUAGES))
    langs = [read()[3] for _ in LANGUAGES]
    require(set(langs) == LANGUAGES)
    count = integer()
    require(0 < count <= 20000)
    for _ in range(count):
        require(data[at:at+2] == b'\x00\x05')
        at += 2
        key = read()[3]
        require(integer() == len(langs))
        for lang in langs:
            yield key, lang, *read()
    require(at == limit)


# Replacements match source tokens once. A custom name containing "Femme" or
# another source token must not be expanded a second time.
_LATIN = r'\bFemme(?: So[uû]le)?'
_LOCAL = {
    'ja': r'ファム(?:・スール)?',
    'zh-hans': r'(?:梵|法姆)(?:[·・](?:醺儿|蘇爾))?',
    'zh-hant': r'(?:梵|法姆)(?:[·・](?:醺儿|蘇爾))?',
    'ru': r'Фамм(?: Суль)?',
    'ko': r'팜(?: 술)?(?P<particle>이라고|이랑|이(?=\s)|과|을|은)?',
}
_SPOKEN = {'ja': 'ふぁむ', 'ko': '후아암', 'ru': 'фамм'}
_PARTICLES = {'이라고': '라고', '이랑': '랑', '이': '가', '과': '와', '을': '를', '은': '는'}


def substitute(key, lang, text, name):
    if key == BOARD:
        require(text in ('FEMME', 'Femme', 'Фамм'))
        return name
    tokens = [_LATIN]
    if lang in _LOCAL:
        tokens.append(_LOCAL[lang])
    if key.startswith('BAR_TALK_CHALLENGE_101_'):
        tokens.append('femme')
        if lang in _SPOKEN:
            tokens.append(_SPOKEN[lang])

    def insert(match):
        part = match.groupdict().get('particle')
        if not part:
            return name
        last = ord(name[-1]) - 0xac00
        return name + (part if 0 <= last < 11172 and last % 28 else _PARTICLES[part])

    return re.sub('|'.join(tokens), insert, text)


def rewrite(data, edits):
    start, size_at = export_range(data)
    out = bytearray()
    pos = start
    for lo, hi, new in edits:
        require(pos <= lo < hi <= len(data) - 4)
        out.extend(data[pos:lo])
        out.extend(new)
        pos = hi
    out.extend(data[pos:])
    result = bytearray(data[:start]) + out
    struct.pack_into('<Q', result, size_at, len(out) - 4)
    export_range(result)
    return bytes(result)


def localize(data, name):
    edits = []
    board = set()
    expected = []
    for key, lang, lo, hi, wide, text in fields(data):
        value = substitute(key, lang, text, name)
        if key == BOARD:
            require(lang not in board)
            board.add(lang)
        if value != text:
            edits.append((lo, hi, string_field(value, wide)))
        expected.append((key, lang, value))
    result = rewrite(data, edits)
    require([(k, l, s) for k, l, _, _, _, s in fields(result)] == expected)
    return result, board


def role(data, stem, name):
    # Replace only the character's credit or the named in-game key.
    item = stem == 'DA_SkillItem_0008'
    previous = string_field('ファムの鍵' if item else 'Femme Soule', item)
    current = string_field(name + 'の鍵' if item else name, item)
    require(data.count(previous) == 1)
    lo = data.index(previous)
    return rewrite(data, [(lo, lo + len(previous), current)])


def generate(raw, paths, name, classic=None):
    """Recreate all eleven overrides. No arbitrary file or chunk comes from a preset."""
    name = canonical(name)
    board = set()
    for key, (stem, hashes) in TABLES.items():
        path = paths.get(key, '')
        require(path.startswith('../../../PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/')
                and path.endswith('/' + stem + '.uasset') and '..' not in path[9:]
                and '\\' not in path and ':' not in path)
        source = raw / key
        require(source.is_file() and not source.is_symlink() and source.stat().st_size <= 4194304)
        data = source.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        require(sha in hashes)
        if len(hashes) > 1 and classic is not None:
            require(sha == hashes[int(classic)])
        if stem.startswith('DA_LocalizeTextData_'):
            result, labels = localize(data, name)
            require(not labels or (stem == 'DA_LocalizeTextData_UI' and not board))
            board.update(labels)
        else:
            result = role(data, stem, name)
        yield key, path, result
    require(board == LANGUAGES)

