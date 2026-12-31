#!/usr/bin/env python3
"""Pack port/assets/art.bin and write port/src/art_meta.blood (see port/CONTRACT.md).

Usage: build_art.py [EXPANDED]
"""
import glob
import os
import re
import struct
import sys

import img
import pak

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Folders under expanded/images, each taken whole.
FOLDERS = ('highway', 'hud', 'loadingscreens', 'menuscreens/main_menu', 'menuscreens/setlist', 'menuscreens/pause',
           'menuscreens/options')
# Files under expanded/images outside those folders that the menu scripts name:
# the panel sprites, the helper pill, the hub highlight bookend, the venue
# backdrop and the vertical tape (its file is in menuscreens/training).
FILES = ('panelsprites/white.img.ps2', 'panelsprites/black.img.ps2', 'helper_pill_body.img.ps2',
         'helper_pill_end.img.ps2', 'pill_128_fill.img.ps2',
         'menuscreens/hub/character_hub_hilite_bookend.img.ps2',
         'menuscreens/training/tape_v_02.img.ps2', 'menuscreens/venue/menu_venue_bg.img.ps2',
         'menuscreens/training/tape_h_02.img.ps2')
# Images added after the font atlases so every existing index and constant in
# art.bin/art_meta.blood (including the font images) stays as it was. Scripts
# name these in the options bonus videos, top rockers and cheats flow states.
APPEND_FILES = ('menuscreens/toprockers/tape_01.img.ps2',
                'menuscreens/toprockers/tape_02.img.ps2',
                'menuscreens/controllerselect/controller_2p_arrow.img.ps2',
                'menuscreens/toprockers/top_rockers_bar_1.img.ps2',
                'menuscreens/toprockers/top_rockers_bar_2.img.ps2',
                'menuscreens/toprockers/top_rockers_hilite_skull.img.ps2',
                'menuscreens/toprockers/toprockers_bg.img.ps2',
                'menuscreens/toprockers/toprockers_overlay.img.ps2',
                'menuscreens/toprockers/toprockers_poster.img.ps2',
                'training/tutorial_guitar.img.ps2', 'training/tutorial_guitar_button_down.img.ps2',
                'menuscreens/band_name/band_name_graphic01.img.ps2',
                'menuscreens/band_name/band_name_graphic02.img.ps2',
                'menuscreens/band_name/band_name_graphic03.img.ps2',
                'menuscreens/band_name/band_name_ticket.img.ps2',
                'menuscreens/band_name/band_name_ticket_bar_overlay.img.ps2',
                'menuscreens/venue/menu_venue_overlay.img.ps2')
# Store artwork appended after the other appended images: the store folder and
# the two character-select textures the store frame uses from its flow-state pak.
# Art for band name entry, delete confirm and alert popup, appended after the
# store images so every earlier index and constant stays the same.
APPEND_AFTER_STORE = ('menuscreens/band_name_underline.img.ps2',
                      'menuscreens/autosave/autosave_poster.img.ps2',
                      'menuscreens/autosave/autosave_underline.img.ps2',
                      'menuscreens/dialogs/dialog_menu_bg.img.ps2',
                      'menuscreens/dialogs/dialog_title_bg.img.ps2',
                      'menuscreens/dialogs/dialog_frame_joiner.img.ps2',
                      'menuscreens/dialogs/dialog_menu_hilight.img.ps2')
APPEND_FOLDERS = ('menuscreens/store',)
APPEND_PAK_IMAGES = (
    ('Char_Select_Frame_BG', 'pak/flow_state/store_songs_fs/store_songs_fs.pak.ps2'),
    ('Char_Select_Hilite1', 'pak/flow_state/store_songs_fs/store_songs_fs.pak.ps2'),
)
# The lag calibration countdown circle and the 2P summary circle. The file
# name starts with a digit, so it gets an explicit constant.
APPEND_NAMED = (
    ('SONG_SUMMARY_CIRCLE_2P', 'menuscreens/songsummary2p/2p_song_summary_circle.img.ps2'),
)
# Career, reward and newspaper screens, appended after all earlier images so
# every existing art.bin index and art_meta constant stays as it was.
CAREER_FOLDERS = ('menuscreens/difficulty2p', 'menuscreens/encore', 'menuscreens/boss',
                  'menuscreens/songsummary')
CAREER_FILES = ('menuscreens/gradient_128.img.ps2',)
# Images the career flow-state paks hold and the loose folders do not.
CAREER_PAK_IMAGES = (
    ('Difficulty_1p_BG', 'pak/flow_state/career_select_difficulty_fs/career_select_difficulty_fs.pak.ps2'),
    ('Difficulty_2p_BG', 'pak/flow_state/coop_career_select_difficulty_fs/coop_career_select_difficulty_fs.pak.ps2'),
    ('Cash_reward_bg', 'pak/flow_state/career_cash_reward_fs/career_cash_reward_fs.pak.ps2'),
    ('Sponsored_Pill', 'pak/flow_state/career_cash_reward_fs/career_cash_reward_fs.pak.ps2'),
    ('Newspaper_BG', 'pak/flow_state/career_newspaper_fs/career_newspaper_fs.pak.ps2'),
    ('Newspaper_BG_2P', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Song_Summary_BG_HELL_2P', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Song_Summary_Wing_2p', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Song_Summary_Wing_2p_Flipped', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Song_Summary_Guitar_Winner_2p', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Song_Summary_Guitar_Loser_2p', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Song_Summary_Icon_Winner_2p', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Song_Summary_Icon_Loser_2p', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Song_Summary_Score_BG_2p', 'pak/flow_state/mp_faceoff_newspaper_fs/mp_faceoff_newspaper_fs.pak.ps2'),
    ('Setlist_BG_Head', 'pak/flow_state/career_setlist_fs/career_setlist_fs.pak.ps2'),
    ('Setlist_BG_Loop', 'pak/flow_state/career_setlist_fs/career_setlist_fs.pak.ps2'),
    ('Setlist_Page1_Head', 'pak/flow_state/career_setlist_fs/career_setlist_fs.pak.ps2'),
    ('Setlist_Page1_Loop', 'pak/flow_state/career_setlist_fs/career_setlist_fs.pak.ps2'),
    ('Setlist_Page2_Head', 'pak/flow_state/career_setlist_fs/career_setlist_fs.pak.ps2'),
    ('Setlist_Page2_Loop', 'pak/flow_state/career_setlist_fs/career_setlist_fs.pak.ps2'),
    ('Setlist_Goldstar', 'pak/flow_state/career_setlist_fs/career_setlist_fs.pak.ps2'),
)
# The co-op/single-player beat-game backdrop, appended after the credits
# photos so no earlier image index moves.
FINAL_PAK_IMAGES = (
    ('Beat_Game_BG', 'pak/flow_state/career_beat_game_fs/career_beat_game_fs.pak.ps2'),
)
# Newspaper character photos: the script builds the name
# Mag_Photo_Guitarist_<profile name>_Outfit<o>_Style<s>; the loose files are
# photo_<asset>_<outfit>[_color<style>].img.ps2 (style 1 has no suffix). Fowlvis
# is the Elroy asset; Ripper and Rockgod are loose leftovers with no profile.
CAREER_PHOTOS = (
    ('Axel', 'axel', 2), ('Casey', 'casey', 2), ('Izzy', 'izzy', 2), ('Judy', 'judy', 2),
    ('Johnny', 'johnny', 2), ('Lars', 'lars', 2), ('Midori', 'midori', 2), ('Xavier', 'xavier', 2),
    ('Satan', 'satan', 2), ('Fowlvis', 'elroy', 1), ('Robot', 'robot', 1),
    ('Slash', 'slash', 1), ('Morello', 'morello', 1), ('Ripper', 'ripper', 1), ('Rockgod', 'rockgod', 1),
)
# Translations of the loading and legal screens.
SKIP = re.compile(r'(boot_legal|loading_text)_[a-z]+$')
# PAK keys of the fonts: the `desc` names of the LoadAsset calls in global_scripts.
FONTS = {0x35C0114B: 'text_a4', 0xE7ACCE1A: 'fontgrid_title_gh3', 0x2706E673: 'num_a7', 0xC0BECB74: 'num_a9',
         0x7D70C638: 'buttonsps2'}


def const(name):
    out = re.sub(r'[^A-Z0-9]+', '_', name.upper()).strip('_')
    if out[:1].isdigit():
        out = 'IMG_' + out
    return out


def add_image(out, seen, path, rel):
    stem = os.path.basename(path)[:-len('.img.ps2')]
    if SKIP.match(stem):
        return
    name = const(stem)
    if name in seen:
        name = const(f'{os.path.basename(os.path.dirname(path))}_{stem}')
    img.need(name not in seen, f'image {rel} collides with {name}')
    seen.add(name)
    with open(path, 'rb') as f:
        out.append((name, img.decode_img(f.read())))


def images(expanded):
    """[(constant, Image)] for the loose images before the fonts."""
    out, seen = [], set()

    for folder in FOLDERS:
        paths = sorted(glob.glob(f'{expanded}/images/{folder}/**/*.img.ps2', recursive=True))
        img.need(paths, f'no images in {folder}')
        for path in paths:
            add_image(out, seen, path, path)
    for rel in FILES:
        path = f'{expanded}/images/{rel}'
        img.need(os.path.exists(path), f'missing image {rel}')
        add_image(out, seen, path, rel)
    return out, seen


def store_appended(expanded):
    """[(constant, Image)] store art added after the earlier appended images."""
    out, seen = [], set()

    def add(name, im):
        if name in seen:
            return
        seen.add(name)
        out.append((name, im))

    for folder in APPEND_FOLDERS:
        paths = sorted(glob.glob(f'{expanded}/images/{folder}/**/*.img.ps2', recursive=True))
        img.need(paths, f'no images in {folder}')
        for path in paths:
            stem = os.path.basename(path)[:-len('.img.ps2')]
            with open(path, 'rb') as f:
                add(const(stem), img.decode_img(f.read()))
    seen_record = set()
    for name, rel in APPEND_PAK_IMAGES:
        key = pak.qbkey(name)
        if key in seen_record:
            continue
        found = False
        for kind, _fname, keys, data in pak.read_pak(f'{expanded}/{rel}'):
            if kind == '.img' and keys[0] == key:
                im = img.decode_img(data)
                im.name = key
                add(const(name), im)
                found = True
                break
        img.need(found, f'missing texture {name}')
        seen_record.add(key)
    return out


def endcredits(expanded):
    """Credits backdrop and 78 team photos, appended after every earlier image."""
    out = []
    bg = f'{expanded}/images/endcredits/0000-gh3_endcredits_bg.img.ps2'
    img.need(os.path.exists(bg), 'missing credits backdrop')
    with open(bg, 'rb') as f:
        out.append(('ENDCREDITS_BG', img.decode_img(f.read())))
    for n in range(1, 79):
        pattern = f'{expanded}/images/endcredits/{n:04d}-*endcredits_photo.img.ps2'
        paths = glob.glob(pattern)
        img.need(len(paths) == 1, f'credits photo {n:02d}: {len(paths)} files')
        with open(paths[0], 'rb') as f:
            out.append((f'ENDCREDITS_PHOTO_{n:02d}', img.decode_img(f.read())))
    return out




def career_extras(expanded, seen):
    """[(constant, Image)] for the career/reward screens, appended last."""
    out = []

    def add(name, im):
        if name in seen:
            return
        seen.add(name)
        out.append((name, im))

    for folder in CAREER_FOLDERS:
        paths = sorted(glob.glob(f'{expanded}/images/{folder}/**/*.img.ps2', recursive=True))
        img.need(paths, f'no images in {folder}')
        for path in paths:
            stem = os.path.basename(path)[:-len('.img.ps2')]
            with open(path, 'rb') as f:
                add(const(stem), img.decode_img(f.read()))
    for rel in CAREER_FILES:
        path = f'{expanded}/images/{rel}'
        img.need(os.path.exists(path), f'missing image {rel}')
        stem = os.path.basename(path)[:-len('.img.ps2')]
        with open(path, 'rb') as f:
            add(const(stem), img.decode_img(f.read()))
    for profile, base, outfits in CAREER_PHOTOS:
        for o in range(1, outfits + 1):
            for st in range(1, 5):
                suffix = '' if st == 1 else f'_color{st}'
                rel = f'magphotos/photo_{base}_{o}{suffix}.img.ps2'
                path = f'{expanded}/images/{rel}'
                if not os.path.exists(path):
                    continue
                key = f'Mag_Photo_Guitarist_{profile}_Outfit{o}_Style{st}'
                with open(path, 'rb') as f:
                    add(key, img.decode_img(f.read()))
    for name, rel in CAREER_PAK_IMAGES:
        key = pak.qbkey(name)
        found = False
        for kind, _fname, keys, data in pak.read_pak(f'{expanded}/{rel}'):
            if kind == '.img' and keys[0] == key:
                im = img.decode_img(data)
                im.name = key
                add(const(name), im)
                found = True
                break
        img.need(found, f'missing texture {name} in {rel}')
    return out


CAREER_STATES_LOOSE = (
    'menuscreens/hub/logo_guitarcenter_128.img.ps2',
    'menuscreens/guitar_select/guitar_select_2p_frame.img.ps2',
    'menuscreens/guitar_select/guitar_select_2p_wing.img.ps2',
    'menuscreens/songsummarydetailed/circle_pen.img.ps2',
)
CAREER_STATES_PAKS = (
    ('pak/flow_state/career_select_character_fs/career_select_character_fs.pak.ps2', (
        'Char_Select_Default', 'Char_Select_Menu_Arrow', 'Char_Select_Hilite1', 'Char_Select_Hilite2',
        'Char_Select_Axel_Off', 'Char_Select_Axel_On', 'Char_Select_Casey_Off', 'Char_Select_Casey_On',
        'Char_Select_Izzy_Off', 'Char_Select_Izzy_On', 'Char_Select_Judy_Off', 'Char_Select_Judy_On',
        'Char_Select_Lars_Off', 'Char_Select_Lars_On', 'Char_Select_Midori_Off', 'Char_Select_Midori_On',
        'Char_Select_Napalm_Off', 'Char_Select_Napalm_On', 'Char_Select_Slash_Off', 'Char_Select_Slash_On',
        'Char_Select_Xavier_Off', 'Char_Select_Xavier_On', 'Char_Select_Satan_Off', 'Char_Select_Satan_On',
        'Char_Select_Morello_Off', 'Char_Select_Morello_On', 'Char_Select_Fowlvis_Off', 'Char_Select_Fowlvis_On',
        'Char_Select_Robot_Off', 'Char_Select_Robot_On', 'Char_Select_Frame_BG', 'Unlock_Dialog_BG',
        'logo_guitarcenter_128',
    )),
    ('pak/flow_state/career_sponsored_fs/career_sponsored_fs.pak.ps2', (
        'sponsor_bg', 'sponsor_photo_krank', 'sponsor_photo_crate', 'sponsor_photo_ernieBall',
        'sponsor_photo_AT', 'sponsor_photo_zildjian', 'sponsor_photo_mackie', 'sponsor_photo_line6',
        'sponsor_papermag', 'Sponsor_Logo_AT', 'Sponsor_Logo_Line6', 'Sponsor_Logo_Zildjian',
        'Sponsor_Logo_Mackie', 'Sponsor_Logo_Krank', 'Sponsor_Logo_ErnieBall', 'Sponsor_Logo_Crate',
    )),
    ('pak/flow_state/career_unlock_1_fs/career_unlock_1_fs.pak.ps2', (
        'Unlock_BG', 'Unlock_Velvet', 'Unlock_Dialog_BG', 'Unlock_Padlock', 'Unlock_Starburst',
        'unlock_dragon', 'unlock_disposed', 'unlock_nemesis', 'unlock_beach', 'unlock_truthangels',
        'unlock_fortune4', 'unlock_assassin', 'unlock_pendulaxe', 'unlock_neversoft', 'unlock_jefe',
        'unlock_jolly', 'unlock_rojimbo', 'unlock_distant', 'unlock_bat', 'unlock_moon', 'unlock_fortune',
    )),
    ('pak/flow_state/career_select_venue_fs/career_select_venue_fs.pak.ps2', (
        'Venue_Poster_Desert', 'Venue_Poster_Backyard', 'Venue_Poster_Odeon',
        'Venue_Poster_Megadome', 'Venue_Poster_Moose', 'Venue_Poster_Prison',
        'menu_venue_poster_hell', 'menu_venue_poster_videoShoot',
    )),
    ('pak/flow_state/career_detailed_stats_fs/career_detailed_stats_fs.pak.ps2', (
        'Detailed_stats_BG', 'Detailed_stats_divider', 'Detailed_stats_sheet_bottom',
        'Detailed_stats_sheet_L', 'Detailed_stats_sheet_R', 'Detailed_stats_sheet_top',
    )),
    ('pak/flow_state/career_beat_game_fs/career_beat_game_fs.pak.ps2', ('Beat_Game_BG',)),
)


def career_states(expanded, seen):
    """Career character/venue/stats/reward/warning art, appended after end credits."""
    out = []

    def add(name, im):
        if name in seen:
            return
        seen.add(name)
        out.append((name, im))

    for rel in CAREER_STATES_LOOSE:
        path = f'{expanded}/images/{rel}'
        img.need(os.path.exists(path), f'missing image {rel}')
        stem = os.path.basename(path)[:-len('.img.ps2')]
        with open(path, 'rb') as f:
            add(const(stem), img.decode_img(f.read()))
    for rel, wanted in CAREER_STATES_PAKS:
        keys = {pak.qbkey(n): n for n in wanted}
        seen_keys = set()
        for kind, _fname, pkeys, data in pak.read_pak(f'{expanded}/{rel}'):
            if kind != '.img' or pkeys[0] not in keys:
                continue
            name = keys[pkeys[0]]
            seen_keys.add(pkeys[0])
            key = const(name)
            if key in seen:
                continue
            im = img.decode_img(data)
            im.name = pkeys[0]
            add(key, im)
        img.need(seen_keys == set(keys), f'missing images in {rel}: {sorted(set(keys) - seen_keys)}')
    # Co-op choose-part poster and highlights, appended last so earlier image
    # indices stay put.
    for path in sorted(glob.glob(f'{expanded}/images/menuscreens/instrumentselect/*.img.ps2')):
        stem = os.path.basename(path)[:-len('.img.ps2')]
        with open(path, 'rb') as f:
            add(const(stem), img.decode_img(f.read()))
    return out


def array(name, kind, values):
    rows = []
    for i in range(0, len(values), 12):
        rows.append('    ' + ', '.join(f'{v}{kind}' for v in values[i:i + 12]) + ',')
    return f'pub const {name}: [{kind}; {len(values)}] = [\n' + '\n'.join(rows).rstrip(',') + '\n]\n'


def signed16(v):
    return v - 0x10000 if v & 0x8000 else v


def font_meta(name, font, index):
    p = 'FONT_' + const(name)
    atlas = font.atlas
    # Boxes are stored in 1/16 texel, on texel centres (1.5 .. 22.5): whole texels from the first one.
    x = [g[0] // 16 for g in font.glyphs]
    y = [g[1] // 16 for g in font.glyphs]
    w = [(g[2] - g[0] + 8) // 16 for g in font.glyphs]
    h = [min((g[3] - g[1] + 8) // 16, atlas.height - g[1] // 16) for g in font.glyphs]
    baseline = [signed16(g[4]) // 16 for g in font.glyphs]
    text = f'\n// {name}\n'
    for key, value in (('IMAGE', index), ('GLYPHS', len(font.glyphs)), ('BASE', font.base), ('SPACE', font.space),
                       ('HEIGHT', font.height)):
        text += f'pub const {p}_{key}: u32 = {value}\n'
    text += array(f'{p}_CHARS', 'u8', list(font.chars))
    for key, values in (('X', x), ('Y', y), ('W', w), ('H', h)):
        text += array(f'{p}_{key}', 'u16', values)
    text += array(f'{p}_BASELINE', 'i16', baseline)
    if any(font.buttons):
        text += array(f'{p}_BUTTONS', 'u8', list(font.buttons))
    return text


def main():
    expanded = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'expanded')
    base, seen = images(expanded)
    fonts = img.fonts(expanded)
    img.need(sorted(fonts) == sorted(FONTS), 'the fonts in global.pak changed')
    first_font = len(base)
    entries = list(base)
    for key, name in FONTS.items():
        entries.append(('FONT_' + const(name) + '_ATLAS', fonts[key].atlas))
    extra = []
    for rel in APPEND_FILES:
        path = f'{expanded}/images/{rel}'
        img.need(os.path.exists(path), f'missing image {rel}')
        add_image(extra, seen, path, rel)
    for name, im in store_appended(expanded):
        if name not in seen:
            seen.add(name)
            extra.append((name, im))
    for rel in APPEND_AFTER_STORE:
        path = f'{expanded}/images/{rel}'
        img.need(os.path.exists(path), f'missing image {rel}')
        add_image(extra, seen, path, rel)
    for name, rel in APPEND_NAMED:
        path = f'{expanded}/images/{rel}'
        img.need(os.path.exists(path), f'missing image {rel}')
        img.need(name not in seen, f'image {rel} collides with {name}')
        seen.add(name)
        with open(path, 'rb') as f:
            extra.append((name, img.decode_img(f.read())))
    for name, im in career_extras(expanded, seen):
        extra.append((name, im))
    for name, im in endcredits(expanded):
        img.need(name not in seen, f'credits image collides with {name}')
        seen.add(name)
        extra.append((name, im))
    for name, rel in FINAL_PAK_IMAGES:
        key = pak.qbkey(name)
        found = False
        for kind, _fname, keys, data in pak.read_pak(f'{expanded}/{rel}'):
            if kind == '.img' and keys[0] == key:
                im = img.decode_img(data)
                im.name = key
                img.need(const(name) not in seen, f'image {name} collides')
                seen.add(const(name))
                extra.append((const(name), im))
                found = True
                break
        img.need(found, f'missing texture {name} in {rel}')
    # Battle/boss cards, attack icons and death meter (guitar_battle.qb.q,
    # guitar_boss.qb.q), appended after the credits so earlier indices stay put.
    for path in sorted(glob.glob(f'{expanded}/images/battle/**/*.img.ps2', recursive=True)):
        add_image(extra, seen, path, path)
    for name, im in career_states(expanded, seen):
        extra.append((name, im))
    # The PS2 memory-card dialog backdrop (ps2_trcs_menu.qb.q's
    # brick_textbox_bg, also in the flow-state paks) appended last so no
    # earlier image index moves.
    brick_path = f'{expanded}/images/menuscreens/boot_brick_textbox.img.ps2'
    img.need(os.path.exists(brick_path), 'missing image menuscreens/boot_brick_textbox.img.ps2')
    img.need('BOOT_BRICK_TEXTBOX' not in seen, 'image BOOT_BRICK_TEXTBOX collides')
    seen.add('BOOT_BRICK_TEXTBOX')
    with open(brick_path, 'rb') as f:
        extra.append(('BOOT_BRICK_TEXTBOX', img.decode_img(f.read())))
    extra_at = len(entries)
    entries.extend(extra)

    offset = 8 + 16 * len(entries)
    table = b''
    for _name, im in entries:
        img.need(len(im.rgba) == im.width * im.height * 4, 'pixel count')
        table += struct.pack('<IHHII', im.name, im.width, im.height, offset, 0)
        offset += len(im.rgba)
    os.makedirs(f'{ROOT}/port/assets', exist_ok=True)
    with open(f'{ROOT}/port/assets/art.bin', 'wb') as f:
        f.write(b'GH3A' + struct.pack('<I', len(entries)) + table)
        for _name, im in entries:
            f.write(im.rgba)

    text = ('// Generated by tools/build_art.py. Do not edit.\n'
            '// Image indices into art.bin, then the fonts. To draw a character c: g = FONT_X_CHARS[c]; copy the box\n'
            '// X, Y, W, H of glyph g from image FONT_X_IMAGE to (pen_x, pen_y + FONT_X_BASE - FONT_X_BASELINE[g]);\n'
            '// advance pen_x by W[g] (FONT_X_SPACE for a space). Scripts add their own spacing and scale.\n'
            '// FONT_X_BASE is 0 for the title font, whose baselines are negative offsets.\n'
            'namespace gh3.art\n\n')
    text += f'pub const IMAGE_COUNT: u32 = {len(entries)}\n'
    for i, (name, _im) in enumerate(entries[:first_font]):
        text += f'pub const {name}: u32 = {i}\n'
    for n, (id_name, _im) in enumerate(extra):
        text += f'pub const {id_name}: u32 = {extra_at + n}\n'
    for n, (key, name) in enumerate(FONTS.items()):
        text += font_meta(name, fonts[key], first_font + n)
    os.makedirs(f'{ROOT}/port/src', exist_ok=True)
    with open(f'{ROOT}/port/src/art_meta.blood', 'w') as f:
        f.write(text)
    print(f'{len(entries)} images, art.bin {offset / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
