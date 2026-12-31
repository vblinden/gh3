#!/usr/bin/env python3
"""Build the career, store and character tables of the port from the extracted disc.

  port/src/campaign_meta.blood      generated: numbers and internal identifiers only (docs/CAMPAIGN.md)

Titles, blurbs and other display text stay on the disc. Usage: build_campaign.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_songs
import pak
import qb
from build_songs import EXP, K, PORT, Ref

OUT = f'{PORT}/src/campaign_meta.blood'
NONE = 0xFFFFFFFF
DIFFICULTIES = build_songs.DIFFICULTIES
SETLISTS = (('CAREER', 'GH3_Career_Songs'), ('COOP', 'GH3_CoopCareer_Songs'),
            ('QUICKPLAY', 'GH3_General_Songs'), ('VERSUS', 'GH3_GeneralP2_Songs'),
            ('VERSUS_COOP', 'GH3_GeneralP2_Songs_Coop'), ('BONUS', 'GH3_Bonus_Songs'))
TIER_FLAGS = (('encorep1', 1), ('encorep2', 2), ('boss', 4), ('nocash', 8))
KINDS = ('SONG', 'VIDEO', 'GUITAR', 'GUITAR_FINISH', 'BASS', 'BASS_FINISH', 'SECRET_GUITAR', 'SECRET_BASS',
         'CHARACTER', 'OUTFIT', 'STYLE')
ITEM_LISTS = (('GUITAR', 'Bonus_Guitars'), ('GUITAR_FINISH', 'Bonus_Guitar_Finishes'), ('BASS', 'Bonus_Basses'),
              ('BASS_FINISH', 'Bonus_Bass_Finishes'), ('SECRET_GUITAR', 'Secret_Guitars'),
              ('SECRET_BASS', 'Secret_Basses'), ('CHARACTER', 'Secret_Characters'), ('OUTFIT', 'Bonus_Outfits'),
              ('STYLE', 'Bonus_Styles'))
BOSS_SONGS = ('bossslash', 'bosstom', 'bossdevil')  # order of boss_character in guitar_events
INSTRUMENT_TYPES = ('guitar', 'bass', '')  # '': drum kits and others without a type

# Rules that are code, not tables. Each must still be in the script, or the build fails.
SCRIPT_RULES = {
    'Progression_SongWon': [r'new_stars = 3 ', r'score >= \$<player_status>\.base_score \* 2\.8 \) new_stars = 5',
                            r'score >= \$<player_status>\.base_score \* 2 \) new_stars = 4',
                            r'new_stars = \( \( \$player1_status\.stars \+ \$player1_status\.stars \) / 2 \)',
                            r'new_score = \( \$player1_status\.score \+ \$player2_status\.score \)'],
    'progression_getdifficulty': [r'get_minimum_difficulty difficulty1 = \( \$current_difficulty \) difficulty2 = \( \$current_difficulty2 \)'],
    'Achievements_SongWon': [r'beaten_coop_as_rhythm = 1', r'beaten_coop_as_lead = 1'],
    'Progression_CheckSongComplete': [r'<stars> > 2 '],
    'Progression_CheckEncoreComplete': [r'<stars> > 2 '],
    'Progression_CheckBossComplete': [r'<stars> > 2 '],
    'Progression_AwardCash': [r'<new_stars> = <old_stars> \) cash = 0'],
    'Progression_TierComplete': [r'current_song = bossdevil', r'\$GH3_Bonus_Songs\.tier1\.songs \[ 24 \]'],
    'setup_unlocks': [r'mod a = <array_count> b = 6 if \( <mod> = 0 \)',
                      r'\$Secret_Guitars \[ <array_count> \]\.id \) params = \{ \( \$default_guitartags \) '
                      r'unlocked_for_purchase = 0 \}',
                      r'\$Bonus_Guitars \[ <array_count> \]\.id \) params = \{ \( \$default_guitartags \) '
                      r'unlocked_for_purchase = 1 \}'],
    'setup_character_tags': [r'Secret_Characters \[ 2 \]\.id \) params = \{ ?unlocked_for_purchase = 0 ?\}'],
    'setup_globaltags': [r'globaltag_checksum = initial_v43'],
    'store_buy_character': [r'musician_instrument\.desc_id \) SetGlobalTags <guitar_id> params = \{ ?unlocked = 1 ?\}'],
}


def pak_globals(path):
    out = {}
    for ext, _name, _keys, data in pak.read_pak(path):
        if ext == '.qb':
            out.update(build_songs.globals_of(data))
    return out


def check_scripts(names):
    """The script rules of SCRIPT_RULES, on the text of the scripts in qb.pak."""
    found = {}
    for ext, _name, _keys, data in pak.read_pak(f'{EXP}/pak/qb.pak.ps2'):
        if ext != '.qb':
            continue
        for key, kind, value in qb.Qb(data, names).sections():
            name = names.name(key)
            if kind == 'script' and name in SCRIPT_RULES:
                found[name] = ' '.join(' '.join(qb.Qb(data, names).script(value)).split())
    for name, patterns in SCRIPT_RULES.items():
        if name not in found:
            raise SystemExit(f'no script {name}')
        for p in patterns:
            if not re.search(p, found[name]):
                raise SystemExit(f'{name}: rule not found: {p}')


def without_text(v):
    """A value with every string blanked, to compare qb.pak with qb_b.pak."""
    if isinstance(v, str):
        return ''
    if isinstance(v, build_songs.Struct):
        return {k: without_text(x) for k, x in v.items()}, v.flags
    if isinstance(v, (list, tuple)):
        return [without_text(x) for x in v]
    return v


class Disc:
    def __init__(self):
        self.g = pak_globals(f'{EXP}/pak/qb.pak.ps2')
        self.other = pak_globals(f'{EXP}/pak/qb_b.pak.ps2')
        self.names = qb.load_names(EXP)
        self.used = set()

    def get(self, name):
        self.used.add(name)
        return self.g[K(name)]

    def ident(self, key):
        got = self.names.get(int(key))
        if got is None or not re.fullmatch(r'[A-Za-z0-9_]+', got):
            raise SystemExit(f'no identifier for {int(key):#x}')
        return got

    def check_other_pak(self):
        for name in sorted(self.used):
            if without_text(self.g[K(name)]) != without_text(self.other.get(K(name))):
                raise SystemExit(f'{name}: qb.pak and qb_b.pak differ in more than text')


def unique(ids, what):
    keys = [K(i) for i in ids]
    if len(set(keys)) != len(keys):
        raise SystemExit(f'{what}: an identifier repeats')
    return {k: i for i, k in enumerate(keys)}


# ---------------------------------------------------------------- tables

def movie_ids(d):
    """The ids of bv_text_array; its first entry is empty."""
    return [d.ident(e.get_('id')) for e in d.get('bv_text_array') if K('id') in e]


def setlists(d, song_index):
    venues = [d.ident(k) for k in d.get('LevelZoneArray')]
    venue_index = unique(venues, 'LevelZoneArray')
    zones = d.get('LevelZones')
    zone_names = [zones[K(v)].get_('name') if K(v) in zones else 'z_viewer' for v in venues]
    movies = movie_ids(d)
    movie_index = unique(movies, 'bv_text_array')

    tiers, starts = [], [0]
    for _label, var in SETLISTS:
        s = d.get(var)
        for n in range(1, s.get_('num_tiers') + 1):
            t = s.get_(f'tier{n}')
            flags = 0
            for f in t.flags:
                bit = [b for name, b in TIER_FLAGS if K(name) == int(f)]
                if not bit:
                    raise SystemExit(f'{var} tier{n}: unknown flag {d.ident(f)}')
                flags |= bit[0]
            unknown = set(t) - {K(x) for x in ('title', 'songs', 'level', 'level2', 'defaultunlocked',
                                                'completion_movie', 'setlist_icon')}
            if unknown:
                raise SystemExit(f'{var} tier{n}: unknown field {sorted(map(d.ident, unknown))}')
            movie = t.get_('completion_movie')
            tiers.append({
                'songs': [song_index[int(k)] for k in t.get_('songs')], 'flags': flags,
                'venue': venue_index[int(t.get_('level'))], 'open': t.get_('defaultunlocked', 0),
                'movie': NONE if movie is None else movie_index[K(movie)],
            })
            if len(set(tiers[-1]['songs'])) != len(tiers[-1]['songs']):
                raise SystemExit(f'{var} tier{n}: a song repeats')
        starts.append(len(tiers))
    return venues, zone_names, movies, tiers, starts


def check_progression(d, var, tiers):
    """The atom graph must say what the tier flags say; return the instrument rewards."""
    by_tier, rewards = {}, []
    for atom in d.get(var):
        script = d.ident(atom.get_('atom_script'))
        params = atom.get_('atom_params')
        deps = atom.get_('depends_on', [])
        if script == 'Progression_UnlockGuitar':
            kind = 'guitar' if K('guitar') in params else 'bass'
            stars = Ref(K('for_stars')) in params.flags
            if not stars and Ref(K('for_difficulty')) not in params.flags:
                raise SystemExit(f'{var}: a reward that is neither for stars nor difficulty')
            diffs = [dep.get_('params').get_('diff') for dep in deps
                     if dep.get_('scr') is not None and d.ident(dep.get_('scr')) == 'Progression_CheckDiff']
            rewards.append((DIFFICULTIES.index(d.ident(diffs[0])), int(stars), kind, params.get_(kind) - 1))
        elif params and 'tier' in {d.ident(k) for k in params}:
            by_tier.setdefault(params.get_('tier'), set()).add(script)
    for n, t in enumerate(tiers, 1):
        want = set()
        if not t['flags'] & 8:
            want = {'Progression_TierSongsComplete', 'Progression_TierComplete'}
            if t['flags'] & 3:
                want |= {'Progression_TierEncoreUnlock', 'Progression_TierEncoreComplete'}
            if t['flags'] & 4:
                want |= {'Progression_TierBossUnlock', 'Progression_TierBossComplete'}
        else:
            want = {'Progression_UnlockTier'}
        if by_tier.get(n) != want:
            raise SystemExit(f'{var} tier {n}: atoms {sorted(by_tier.get(n, []))} do not match the flags')
    return rewards



def characters(d):
    bodies = d.get('musician_body')
    body_ids = [d.ident(b.get_('desc_id')) for b in bodies]
    body_index = unique(body_ids, 'musician_body')
    # Some records have none, or zero.
    body_assets = [d.ident(b.get_('asset_context')) if b.get_('asset_context') else '' for b in bodies]

    instruments = []
    for e in d.get('musician_instrument'):
        kind = d.ident(e.get_('type')).lower() if e.get_('type') else ''
        if kind not in INSTRUMENT_TYPES:
            raise SystemExit(f'musician_instrument: type {kind!r} of {d.ident(e.get_("desc_id"))}')
        path = e.get_('pak').replace('\\\\', '\\').split('\\')[-1]
        instruments.append({'id': d.ident(e.get_('desc_id')), 'type': INSTRUMENT_TYPES.index(kind),
                            'family': d.ident(e.get_('guitar')) if e.get_('guitar') else '', 'asset': path.split('.')[0]})
    instrument_index = unique([i['id'] for i in instruments], 'musician_instrument')

    profiles = []
    for p in d.get('Musician_Profiles'):
        body, inst = p.get_('musician_body'), p.get_('musician_instrument')
        profiles.append({
            'id': p.get_('name'), 'kind': d.ident(p.get_('type')),
            'body': NONE if body is None else body_index[int(body.get_('desc_id'))],
            'instrument': NONE if inst is None else instrument_index[int(inst.get_('desc_id'))],
            'styles': [len(o.get_('styleids')) for o in p.get_('outfits', [])],
        })
    unique([p['id'] for p in profiles], 'Musician_Profiles')
    return body_ids, body_assets, body_index, instruments, instrument_index, profiles


def store(d, song_index, bonus, body_index, instrument_index):
    """(kind, id, price, owned at the start, for sale at the start, ref)"""
    items = []
    prices = d.get('store_song_data')
    names = {s: n for n, s in song_index.items()}
    for song in bonus:
        key = names[song]
        if key in prices:
            items.append(('SONG', d.ident(key), prices[key].get_('price'), 0, 1, song))
    if len(items) != len(prices):
        raise SystemExit('store_song_data names a song that is no bonus song')
    movies = unique(movie_ids(d), 'bv_text_array')
    for v in d.get('Bonus_videos'):
        items.append(('VIDEO', d.ident(v.get_('id')), v.get_('price'), 0, 1, movies.get(int(v.get_('id')), NONE)))
    for kind, var in ITEM_LISTS:
        for n, e in enumerate(d.get(var)):
            key = int(e.get_('id'))
            owned, sale = 0, 1
            if kind in ('SECRET_GUITAR', 'SECRET_BASS'):
                sale = 0
            if kind == 'CHARACTER' and n < 3:
                sale = 0
            if kind == 'STYLE' and n % 6 == 0:
                owned = 1
            table = body_index if kind in ('CHARACTER', 'OUTFIT', 'STYLE') else instrument_index
            items.append((kind, d.ident(e.get_('id')), e.get_('price'), owned, sale, table[key]))
    return items


# ---------------------------------------------------------------- output

class Out:
    def __init__(self):
        self.lines = ['namespace gh3.campaign', '',
                      '// Generated by tools/build_campaign.py from the scripts. Do not edit. See docs/CAMPAIGN.md.',
                      '// Numbers and internal identifiers only. A song is its index in gh3.songs.', '',
                      f'pub const NONE: u32 = {NONE}u32']

    def const(self, name, value, typ='u32'):
        self.lines.append(f'pub const {name}: {typ} = {value}{typ}')

    def table(self, name, values, typ='u32'):
        if not values:
            raise SystemExit(f'{name}: empty')
        self.lines.append(f'pub const {name}: [{typ}; {len(values)}] = [')
        if typ == 'str':
            self.lines.extend(f'    {build_songs.quote(v)}' for v in values)
        else:
            row = [f'{v}{typ}' for v in values]
            self.lines.extend('    ' + ', '.join(row[i:i + 12]) + ',' for i in range(0, len(row), 12))
        self.lines.append(']')

    def section(self, title):
        self.lines += ['', f'// {title}']


def flat(lists):
    """Start offsets and the joined values of a list of lists."""
    starts, values = [0], []
    for x in lists:
        values += x
        starts.append(len(values))
    return starts, values


FUNCTIONS = '''
pub fn setlist_tier_count(s: u32) -> u32 {
    SETLIST_START[s.to_u64() + 1u64] - SETLIST_START[s.to_u64()]
}

/// Index into the TIER_ tables of tier t (from 0) of setlist s.
pub fn tier(s: u32, t: u32) -> u32 {
    SETLIST_START[s.to_u64()] + t
}

/// Songs of a tier with its boss and encores.
pub fn tier_size(i: u32) -> u32 {
    TIER_SONG_START[i.to_u64() + 1u64] - TIER_SONG_START[i.to_u64()]
}

pub fn tier_song(i: u32, k: u32) -> u32 {
    TIER_SONGS[(TIER_SONG_START[i.to_u64()] + k).to_u64()]
}

/// Songs of a tier without its boss and encores (Progression_GetNumTierSong).
pub fn tier_regular_count(i: u32) -> u32 {
    let f = TIER_FLAGS[i.to_u64()]
    let n = tier_size(i)
    if (f & TIER_ENCORE_P1) != 0u32 { n -= 1u32 }
    if (f & TIER_ENCORE_P2) != 0u32 { n -= 1u32 }
    if (f & TIER_BOSS) != 0u32 { n -= 1u32 }
    n
}

/// Place of the encore the career plays (Progression_GetEncoreSong, type any), or NONE.
pub fn tier_encore_slot(i: u32) -> u32 {
    if (TIER_FLAGS[i.to_u64()] & (TIER_ENCORE_P1 | TIER_ENCORE_P2)) == 0u32 { return NONE }
    tier_size(i) - 1u32
}

/// Place of the boss song (Progression_GetBossSong), or NONE.
pub fn tier_boss_slot(i: u32) -> u32 {
    let f = TIER_FLAGS[i.to_u64()]
    if (f & TIER_BOSS) == 0u32 { return NONE }
    if (f & TIER_ENCORE_P1) != 0u32 { tier_size(i) - 2u32 } else { tier_size(i) - 1u32 }
}

/// Stars for a won song (Progression_SongWon).
pub fn song_stars(score: i32, base_score: i32) -> u32 {
    let ratio = score.to_f32()
    let base = base_score.to_f32()
    if ratio >= base * 2.8f32 { 5u32 } else if ratio >= base * 2.0f32 { 4u32 } else { 3u32 }
}

/// Cash for raising the best stars of a career song (Cash_System_rules), 0 if there is no rule.
pub fn cash_reward(difficulty: u32, old_stars: u32, new_stars: u32) -> u32 {
    for r in 0u32..CASH_RULES {
        let i = r.to_u64()
        if CASH_DIFFICULTY[i] == difficulty && CASH_OLD_STARS[i] == old_stars && CASH_NEW_STARS[i] == new_stars {
            return CASH_AMOUNT[i]
        }
    }
    0u32
}

pub fn profile_outfit_count(p: u32) -> u32 {
    PROFILE_OUTFIT_START[p.to_u64() + 1u64] - PROFILE_OUTFIT_START[p.to_u64()]
}

pub fn profile_style_count(p: u32, outfit: u32) -> u32 {
    PROFILE_STYLE_COUNTS[(PROFILE_OUTFIT_START[p.to_u64()] + outfit).to_u64()]
}
'''

TESTS = '''
test "campaign: setlists point at songs and venues" {
    assert SETLIST_START[0u64] == 0u32 && SETLIST_START[SETLISTS.to_u64()] == TIERS
    for s in 0u32..SETLISTS { assert setlist_tier_count(s) > 0u32 }
    for i in 0u32..TIERS {
        assert tier_size(i) > 0u32
        assert TIER_VENUE[i.to_u64()] < VENUES
        assert TIER_MOVIE[i.to_u64()] == NONE || TIER_MOVIE[i.to_u64()] < MOVIES
        assert TIER_DEFAULT_UNLOCKED[i.to_u64()] <= tier_size(i)
        for k in 0u32..tier_size(i) {
            assert tier_song(i, k) < gh3.songs.COUNT
            for j in 0u32..k { assert tier_song(i, j) != tier_song(i, k) }
        }
    }
}

test "campaign: the career setlist is the one of songs_meta" {
    assert setlist_tier_count(SETLIST_CAREER) == gh3.songs.TIER_COUNT
    for t in 0u32..gh3.songs.TIER_COUNT {
        let i = tier(SETLIST_CAREER, t)
        assert tier_size(i) == gh3.songs.tier_song_count(t)
        assert (tier_encore_slot(i) != NONE) == gh3.songs.tier_has_encore(t)
        assert (tier_boss_slot(i) != NONE) == gh3.songs.tier_has_boss(t)
        for k in 0u32..tier_size(i) { assert tier_song(i, k) == gh3.songs.tier_song(t, k) }
    }
    let bonus = tier(SETLIST_BONUS, 0u32)
    assert tier_size(bonus) == gh3.songs.BONUS_COUNT
    for k in 0u32..gh3.songs.BONUS_COUNT { assert tier_song(bonus, k) == gh3.songs.bonus_song(k) }
    assert tier_song(bonus, 24u32) == BEAT_GAME_SONG
}

test "campaign: boss tiers hold the boss songs" {
    let second = tier(SETLIST_CAREER, 1u32)
    assert tier_regular_count(second) == 4u32
    assert tier_song(second, tier_boss_slot(second)) == BOSS_SONG[1u64]
    let fifth = tier(SETLIST_CAREER, 4u32)
    assert tier_song(fifth, tier_boss_slot(fifth)) == BOSS_SONG[0u64]
    let last = tier(SETLIST_CAREER, 7u32)
    assert tier_encore_slot(last) == NONE
    assert tier_song(last, tier_boss_slot(last)) == BOSS_SONG[2u64]
}

test "campaign: cash and stars" {
    for diff in 0u32..4u32 {
        assert cash_reward(diff, 0u32, 3u32) > 0u32
        assert cash_reward(diff, 0u32, 5u32) == cash_reward(diff, 0u32, 3u32) + cash_reward(diff, 3u32, 5u32)
        assert cash_reward(diff, 0u32, 5u32) == cash_reward(diff, 0u32, 4u32) + cash_reward(diff, 4u32, 5u32)
        assert cash_reward(diff, 5u32, 5u32) == 0u32
    }
    assert cash_reward(3u32, 0u32, 5u32) == 1800u32
    assert song_stars(1999i32, 1000i32) == 3u32
    assert song_stars(2000i32, 1000i32) == 4u32
    assert song_stars(2800i32, 1000i32) == 5u32
}

test "campaign: store items and rewards are in range" {
    for i in 0u32..ITEMS {
        let k = ITEM_KIND[i.to_u64()]
        let r = ITEM_REF[i.to_u64()]
        assert ITEM_PRICE[i.to_u64()] > 0u32
        assert k <= KIND_STYLE
        if k == KIND_SONG {
            assert r < gh3.songs.COUNT
        } else if k == KIND_VIDEO {
            assert r == NONE || r < MOVIES
        } else if k < KIND_CHARACTER {
            assert r < INSTRUMENTS
        } else {
            assert r < BODIES
        }
    }
    for i in 0u32..REWARDS {
        assert REWARD_DIFFICULTY[i.to_u64()] < 4u32
        let item = REWARD_ITEM[i.to_u64()]
        assert ITEM_KIND[item.to_u64()] == KIND_SECRET_GUITAR || ITEM_KIND[item.to_u64()] == KIND_SECRET_BASS
    }
}

test "campaign: profiles and defaults are in range" {
    for p in 0u32..PROFILES {
        let i = p.to_u64()
        assert PROFILE_BODY[i] == NONE || PROFILE_BODY[i] < BODIES
        assert PROFILE_INSTRUMENT[i] == NONE || PROFILE_INSTRUMENT[i] < INSTRUMENTS
        for o in 0u32..profile_outfit_count(p) { assert profile_style_count(p, o) > 0u32 }
    }
    for k in 0u32..FREE_GUITARS { assert INSTRUMENT_TYPE[FREE_GUITAR[k.to_u64()].to_u64()] == TYPE_GUITAR }
    for k in 0u32..FREE_BASSES { assert INSTRUMENT_TYPE[FREE_BASS[k.to_u64()].to_u64()] == TYPE_BASS }
    assert INSTRUMENT_TYPE[DEFAULT_GUITAR.to_u64()] == TYPE_GUITAR
    assert INSTRUMENT_TYPE[DEFAULT_BASS.to_u64()] == TYPE_BASS
}
'''


def main():
    d = Disc()
    check_scripts(d.names)
    songs = build_songs.load_songs(d.g)
    song_index = {s['key']: s['index'] for s in songs}
    by_name = {s['name']: s['index'] for s in songs}

    venues, zones, movies, tiers, starts = setlists(d, song_index)
    career = tiers[starts[0]:starts[1]]
    coop = tiers[starts[1]:starts[2]]
    bonus = tiers[starts[5]]['songs']
    rewards = {0: check_progression(d, 'GH3_Career_Progression', career),
               1: check_progression(d, 'GH3_CoopCareer_Progression', coop)}
    required = [[d.get(v).get_(x) for x in DIFFICULTIES]
                for v in ('GH3_Career_NumSongToProgress', 'GH3_COOPCareer_NumSongToProgress')]
    cash = d.get('Cash_System_rules')

    body_ids, body_assets, body_index, instruments, instrument_index, profiles = characters(d)
    items = store(d, song_index, bonus, body_index, instrument_index)
    free_guitars = [instrument_index[int(k)] for k in d.get('Free_Guitars')]
    free_basses = [instrument_index[int(k)] for k in d.get('Free_Basses')]
    defaults = d.get('default_characterguitartags')
    bandtags = d.get('default_bandtags')
    topscores = [d.get(f'default_topscores_{x}').get_(f'score{i}') for x in DIFFICULTIES for i in range(1, 6)]
    save = [t for t in d.get('memcard_file_types_PS2')][0]
    num_bands = d.get('num_career_bands')
    d.check_other_pak()

    o = Out()
    o.section('Setlists. Tiers of all setlists are in one list; SETLIST_START says which are whose.')
    for i, (label, _var) in enumerate(SETLISTS):
        o.const(f'SETLIST_{label}', i)
    for name, bit in TIER_FLAGS:
        o.const(f'TIER_{dict(encorep1="ENCORE_P1", encorep2="ENCORE_P2").get(name, name.upper())}', bit)
    o.const('SETLISTS', len(SETLISTS))
    o.const('TIERS', len(tiers))
    o.table('SETLIST_START', starts)
    song_starts, tier_songs = flat([t['songs'] for t in tiers])
    o.table('TIER_SONG_START', song_starts)
    o.table('TIER_SONGS', tier_songs)
    o.table('TIER_FLAGS', [t['flags'] for t in tiers])
    o.table('TIER_VENUE', [t['venue'] for t in tiers])
    o.table('TIER_DEFAULT_UNLOCKED', [t['open'] for t in tiers])
    o.table('TIER_MOVIE', [t['movie'] for t in tiers])

    o.section('Venues (LevelZoneArray) and movies (bv_text_array).')
    o.const('VENUES', len(venues))
    o.table('VENUE_ID', venues, 'str')
    o.table('VENUE_ZONE', zones, 'str')
    o.const('MOVIES', len(movies))
    o.table('MOVIE_ID', movies, 'str')

    o.section('Progression. Rows of SONGS_TO_PROGRESS: career, co-op; columns: easy, medium, hard, expert.')
    o.const('PASS_STARS', 3)
    o.table('SONGS_TO_PROGRESS', required[0] + required[1])
    o.table('BOSS_SONG', [by_name[n] for n in BOSS_SONGS])
    o.const('BEAT_GAME_SONG', bonus[24])

    o.section('Cash_System_rules.')
    o.const('CASH_RULES', len(cash))
    o.table('CASH_DIFFICULTY', [DIFFICULTIES.index(d.ident(r.get_('diff'))) for r in cash])
    o.table('CASH_OLD_STARS', [r.get_('oldstars') for r in cash])
    o.table('CASH_NEW_STARS', [r.get_('newstars') for r in cash])
    o.table('CASH_AMOUNT', [r.get_('cash') for r in cash])

    o.section('Character bodies (musician_body).')
    o.const('BODIES', len(body_ids))
    o.table('BODY_ID', body_ids, 'str')
    o.table('BODY_ASSET', body_assets, 'str')

    o.section('Guitars and basses (musician_instrument).')
    o.const('TYPE_GUITAR', 0)
    o.const('TYPE_BASS', 1)
    o.const('TYPE_OTHER', 2)
    o.const('INSTRUMENTS', len(instruments))
    o.table('INSTRUMENT_ID', [i['id'] for i in instruments], 'str')
    o.table('INSTRUMENT_TYPE', [i['type'] for i in instruments])
    o.table('INSTRUMENT_FAMILY', [i['family'] for i in instruments], 'str')
    o.table('INSTRUMENT_ASSET', [i['asset'] for i in instruments], 'str')

    o.section('Band member profiles (Musician_Profiles).')
    o.const('PROFILES', len(profiles))
    o.table('PROFILE_ID', [p['id'] for p in profiles], 'str')
    o.table('PROFILE_KIND', [p['kind'] for p in profiles], 'str')
    o.table('PROFILE_BODY', [p['body'] for p in profiles])
    o.table('PROFILE_INSTRUMENT', [p['instrument'] for p in profiles])
    outfit_starts, style_counts = flat([p['styles'] for p in profiles])
    o.table('PROFILE_OUTFIT_START', outfit_starts)
    o.table('PROFILE_STYLE_COUNTS', style_counts)

    o.section('Store. ITEM_REF: a song, a movie, an instrument or a body, by ITEM_KIND.')
    for i, k in enumerate(KINDS):
        o.const(f'KIND_{k}', i)
    o.const('ITEMS', len(items))
    o.table('ITEM_KIND', [KINDS.index(x[0]) for x in items])
    o.table('ITEM_ID', [x[1] for x in items], 'str')
    o.table('ITEM_PRICE', [x[2] for x in items])
    o.table('ITEM_OWNED', [x[3] for x in items])
    o.table('ITEM_FOR_SALE', [x[4] for x in items])
    o.table('ITEM_REF', [x[5] for x in items])
    o.const('FREE_GUITARS', len(free_guitars))
    o.table('FREE_GUITAR', free_guitars)
    o.const('FREE_BASSES', len(free_basses))
    o.table('FREE_BASS', free_basses)

    o.section('Instrument rewards of the two careers, in the order of the progression lists.')
    rows = []
    for mode, found in rewards.items():
        for difficulty, stars, kind, n in found:
            want = 'SECRET_GUITAR' if kind == 'guitar' else 'SECRET_BASS'
            rows.append((mode, difficulty, stars, [i for i, x in enumerate(items) if x[0] == want][n]))
    o.const('REWARDS', len(rows))
    o.table('REWARD_COOP', [r[0] for r in rows])
    o.table('REWARD_DIFFICULTY', [r[1] for r in rows])
    o.table('REWARD_FIVE_STARS', [r[2] for r in rows])
    o.table('REWARD_ITEM', [r[3] for r in rows])

    o.section('A new save (guitar_globaltags).')
    o.const('CAREER_BANDS', num_bands)
    o.const('START_CASH', bandtags.get_('cash'))
    o.const('DEFAULT_GUITAR', instrument_index[int(defaults.get_('current_selected_guitar'))])
    o.const('DEFAULT_BASS', instrument_index[int(defaults.get_('current_selected_bass'))])
    o.table('DEFAULT_TOP_SCORES', topscores)

    o.section('PS2 memory card file (memcard_file_types_PS2, Mc::CSaveMgr::sSaveFileToCard).')
    o.const('SAVE_VERSION', save.get_('version'))
    o.const('SAVE_FIXED_SIZE', save.get_('fixed_size'))
    o.const('SAVE_HEADER_SIZE', 28)
    o.const('SAVE_BLOCK_SIZE', 1024)
    o.const('SAVE_FILL_BYTE', 105)

    with open(OUT, 'w') as f:
        f.write('\n'.join(o.lines) + '\n' + FUNCTIONS + TESTS)
    print(f'{os.path.relpath(OUT)}: {len(tiers)} tiers in {len(SETLISTS)} setlists, {len(items)} store items, '
          f'{len(rows)} rewards, {len(cash)} cash rules, {len(profiles)} profiles, {len(body_ids)} bodies, '
          f'{len(instruments)} instruments, {len(venues)} venues, {len(movies)} movies')


if __name__ == '__main__':
    main()
