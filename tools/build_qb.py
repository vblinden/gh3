#!/usr/bin/env python3
"""Compile QB scripts from the disc into the form port/src/qb.blood runs. See docs/SCRIPT.md.

Usage: build_qb.py [EXPANDED [OUT]]     defaults: expanded port/assets/qb.bin
       build_qb.py --coverage [EXPANDED]  compile every script of qb.pak and count

The output holds game data: never commit it.
"""
import os
import re
import struct
import sys

import pak
import qb
import qb_asm
import qb_tests_data

ROOTS = [
         'move_2d_elements_to_default', 'setup_hud', 'update_score_fast', 'hud_move_note_scorebar',
         'hud_flip_note_streak_num', 'hud_show_note_streak_combo', 'GH_SFX_Note_Streak_SinglePlayer',
         'hud_flash_red_bg_p1', 'hud_flash_red_bg_p2', 'hud_flash_red_bg_kill', 'hud_activated_star_power',
         'hud_activated_star_power_spawned', 'kill_pulsate_star_power_bulbs', 'create_main_menu',
         'glow_menu_element', 'Menu_Music_On', 'setup_user_option_tags', 'retail_menu_focus', 'retail_menu_unfocus',
         'guitar_menu_highlighter', 'create_options_menu', 'anim_float', 'options_menu_hilight',
         'options_change_index', 'options_select_manage_band', 'generic_menu_up_or_down_sound',
         'create_audio_settings_menu', 'destroy_audio_settings_menu', 'menu_audio_settings_focus',
         'menu_audio_settings_unfocus', 'menu_audio_settings_lock_selection', 'menu_audio_settings_press_back',
         'menu_audio_settings_increase_selection_volume', 'menu_audio_settings_lower_selection_volume',
         'menu_audio_settings_increase_volume_guitar_check', 'menu_audio_settings_lower_volume_guitar_check',
         'menu_audio_settings_highlight_item', 'menu_audio_settings_remove_highlight',
         'menu_audio_settings_update_band_volume', 'menu_audio_settings_update_guitar_volume',
         'menu_audio_settings_update_sfx_volume', 'menu_audio_settings_get_buss_volume',
         'menu_audio_settings_band_volume_sound', 'menu_audio_settings_guitar_volume_sound',
         'menu_audio_settings_fx_volume_sound', 'menu_audio_settings_toggle_stereo', 'aom_move_pointer',
         'aom_hilite_knob', 'aom_spawn_ping', 'ChangeSpinalTapVolume', 'create_video_settings_menu',
         'destroy_video_settings_menu', 'vom_focus', 'vom_unfocus', 'menu_video_settings_select_calibrate_lag',
         'menu_video_settings_select_progressive_scan', 'menu_video_settings_select_widescreen',
         'create_controller_settings_menu', 'destroy_controller_settings_menu',
         'controller_settings_menu_highlighter', 'controller_settings_menu_update_lefty_flip_p1_value',
         'controller_settings_menu_update_lefty_flip_p2_value', 'controller_settings_menu_choose_lefty_flip_p1',
         'controller_settings_menu_choose_lefty_flip_p2', 'controller_settings_menu_choose_star_power',
         'controller_settings_menu_choose_whammy_bar', 'create_data_settings_menu', 'destroy_data_settings_menu',
         'menu_data_settings_savegame_focus', 'menu_data_settings_savegame_unfocus',
         'menu_data_settings_loadgame_focus', 'menu_data_settings_loadgame_unfocus',
         'menu_data_settings_autosave_focus', 'menu_data_settings_autosave_unfocus',
         'menu_data_settings_toggle_autosave', 'menu_data_settings_select_save_game',
         'menu_data_settings_select_load_game', 'create_bonus_videos_menu', 'bonus_videos_scroll_up',
         'bonus_videos_scroll_down', 'setup_store_tags', 'create_top_rockers_menu', 'destroy_top_rockers_menu',
         'create_cheats_menu', 'destroy_cheats_menu', 'show_cheat_warning', 'cheats_create_guitar',
         'cheats_morph_hilite', 'toggle_cheat', 'toggle_hyperspeed', 'enter_new_cheat', 'create_choose_band_menu',
         'destroy_choose_band_menu', 'menu_choose_band_make_selection', 'get_band_game_mode_name',
         'create_manage_band_menu', 'destroy_manage_band_menu', 'manage_band_highlighter',
         'menu_manage_band_rename_band', 'menu_manage_band_delete_band', 'create_enter_band_name_menu',
         'destroy_enter_band_name_menu', 'enter_band_name_reset_variables',
         'enter_band_name_reset_user_control_helpers', 'blinker', 'enter_band_name_change_character',
         'change_character_up', 'change_character_down', 'band_advance_pointer', 'band_retreat_pointer',
         'confirm_band_name', 'enter_band_name_remove_focus', 'enter_band_name_refocus', 'ebn_take_away_blinker',
         'ebn_put_back_blinker', 'menu_ebn_get_band_name_text', 'menu_ebn_refresh_band_name',
         'menu_ebn_update_marker', 'create_confirm_band_delete_menu', 'destroy_confirm_band_delete_menu',
         'create_confirm_band_delete_warning_text', 'create_confirm_band_delete_warning_menu_options',
         'menu_confirm_band_delete_highlight_no', 'menu_confirm_band_delete_highlight_yes',
         'menu_confirm_band_delete_select_no', 'menu_confirm_band_delete_select_yes', 'create_alert_popup',
         'destroy_alert_popup', 'set_store_came_from_options', 'get_current_band_info', 'create_store_menu',
         'destroy_store_menu', 'menu_store_focus', 'menu_store_go_back', 'setup_store_hub', 'shut_down_store_hub',
         'store_camera_script', 'store_camera_wait', 'create_store_window_frame', 'destroy_store_window_frame',
         'store_update_band_cash', 'set_store_purchase_price', 'create_store_songs_menu', 'destroy_store_songs_menu',
         'store_scroll_info', 'find_bonus_info', 'menu_store_find_guitar_index_for_blurb', 'set_store_song_title',
         'store_songs_left', 'store_songs_right', 'store_songs_buy', 'create_store_character_menu', 'store_go_back',
         'create_store_characters_menu', 'destroy_store_characters_menu', 'create_store_outfits_menu',
         'destroy_store_outfits_menu', 'create_store_styles_menu', 'destroy_store_styles_menu',
         'store_get_name_from_id', 'store_get_outfit_name_from_id', 'store_buy_character',
         'monitor_store_shadow_character', 'store_update_already_bought_for_character',
         'get_instrument_from_character', 'store_show_character', 'Store_Update_Player_Status_p1',
         'Store_Update_Player_Status_p2', 'Store_Update_Player_Status', 'store_find_character_blurb_by_id',
         'store_next_character', 'store_previous_character', 'store_build_character_outfit_name',
         'store_find_outfit_and_style_indices', 'store_prune_styles_array', 'store_debug_givebandcash',
         'create_store_guitars_menu', 'destroy_store_guitars_menu', 'store_guitar_buy_guitar',
         'store_guitar_previous_guitar', 'store_guitar_next_guitar', 'find_guitar_index_by_id', 'store_show_guitar',
         'store_update_guitar_blackout', 'store_monitor_goal_guitar_index', 'store_monitor_goal_guitar_finish',
         'store_update_already_bought_for_guitar', 'create_store_guitar_finishes_menu',
         'destroy_store_guitar_finishes_menu', 'store_add_secret_guitars_and_basses', 'store_do_guitar_load',
         'RotateGuitar', 'store_show_price_tag', 'destroy_store_price_tag', 'store_show_already_owned',
         'store_hide_already_owned', 'create_store_videos_menu', 'destroy_store_videos_menu',
         'set_store_videos_title', 'store_videos_left', 'store_videos_right', 'store_videos_buy',
         'rotate_element_360', 'select_guitar_change_blurb_text', 'select_guitar_scroll_instrument_info',
         'generic_select_monitor', 'generic_select_monitor_finish', 'generic_select_monitor_wait',
         'setlist_preview_wait_and_become_ready', 'setlist_songpreview_monitor', 'LoadPakAsync_callback',
         'create_calibrate_lag_menu', 'destroy_calibrate_lag_menu', 'calibrate_lag_fill_options',
         'calibrate_lag_update_text', 'menu_calibrate_focus', 'menu_calibrate_unfocus',
         'menu_calibrate_lag_create_circles', 'menu_calibrate_go_back', 'menu_calibrate_lag_destroy_circles',
         'do_calibration_update', 'cl_fade_circle', 'cl_do_ping', 'menu_calibrate_lag_do_guitar_check_choose',
         'menu_calibrate_lag_do_guitar_check_up_down', 'menu_calibrate_lag_say_lines_are_even',
         'kill_off_and_finish_calibration', 'get_closest_circle_above_line',
         'menu_calibrate_lag_finish_up_calibration', 'menu_calibrate_lag_reset_lag',
         'menu_calibrate_lag_manual_choose', 'menu_calibrate_lag_manual_back', 'menu_calibrate_lag_manual_up',
         'menu_calibrate_lag_manual_down', 'menu_calibrate_lag_adjust', 'create_whammy_bar_calibration_menu',
         'destroy_whammy_bar_calibration_menu', 'menu_whammy_bar_calibration_enter_sample',
         'menu_whammy_bar_update_resting_message', 'menu_whammy_bar_do_poster_morph',
         'create_star_power_trigger_calibration_menu', 'destroy_star_power_trigger_calibration_menu',
         'menu_star_power_trigger_pow_check', 'menu_star_power_trigger_enter_position', 'cheats_zoomin_guitar',
         'cheats_zoomout_guitar', 'create_cheat_guitar_strum', 'stop_guitar_strum', 'cheats_watch_buttons',
         'cheats_create_pressed_notes', 'cheats_destroy_pressed_notes', 'unlock_cheat', 'updateUnlockedCheats',
         'cheat_award_text', 'hide_pressed_notes', 'show_pressed_note', 'menu_bonus_videos_play_video',
         'PlayMovieAndWait', 'pre_movie_cleanup', 'post_movie_reset', 'PauseFullScreenMovie',
         'UnPauseFullScreenMovie', 'fadetoblack_wait_and_die', 'create_credits_menu', 'destroy_credits_menu',
         'scrolling_list_begin', 'scrolling_list_init_credits', 'scrolling_list_add_item',
         'scrolling_list_move_item', 'scrolling_list_queue_next_item', 'fade_in_credit_item', 'start_team_photos',
         'fadein_team_photos', 'ui_flow_manager_respond_to_action', 'start_flow_manager', 'shut_down_flow_manager',
         'get_flow_manager_action_state', 'career_check_for_beat_game', 'career_fail_song_fs_decider',
         'career_find_newspaper_successor', 'career_autosave_or_setlist', 'career_autosave_venue_select',
         'career_select_difficulty_flow_state_func', 'career_enter_band_name_flow_state_func', 'start_encore',
         'start_boss', 'career_song_ended_select_quit', 'career_fail_song_select_quit',
         'find_career_unlock_successor', 'career_end_credits_quit', 'set_current_battle_first_play',
         'get_current_battle_first_play', 'get_current_first_play', 'should_play_boss_intro', 'wuss_out_transition',
         'delayed_continue_or_some_crap', 'progression_push_current', 'progression_pop_current',
         'end_credits_quit_fs_decider', 'career_restart_song', 'career_go_to_practice_setup',
         'career_go_to_tutorial_setup', 'unload_pak_then_start_song', 'unload_screen_pak_then_start_boss',
         'prepare_bassist_for_encore', 'create_select_difficulty_menu', 'destroy_select_difficulty_menu',
         'selected_difficulty', 'sd_highlight_menuitem', 'select_difficulty_generic_sound',
         'temp_selected_difficulty', 'menu_sd_back_up', 'menu_sd_move_highlight', 'get_diff_completion_text',
         'create_setlist_menu', 'destroy_setlist_menu', 'create_setlist_scrolling_menu',
         'destroy_setlist_scrolling_menu', 'destroy_setlist_songpreview_monitor', 'setlist_choose_song',
         'setlist_debug_completesong', 'setlist_debug_unlockall', 'setlist_scroll',
         'setlist_display_random_bg_image', 'change_tab', 'reset_vars', 'IsSongAvailable', 'create_sl_assets',
         'get_quickplay_song_score', 'get_quickplay_song_stars', 'setlist_show_helperbar', 'set_song_icon',
         'get_tier_from_song', 'clear_setlist_clip_and_art', 'display_as_made_famous_by', 'setlist_go_back',
         'displaySprite', 'displayText', 'destroy_setlist_menu_practice', 'retry_highlight_focus',
         'newsong_highlight_focus', 'quit_highlight_focus', 'practice_highlight_focus', 'menu_focus', 'menu_unfocus',
         'create_song_ended_menu', 'destroy_song_ended_menu', 'song_ended_menu_select_retry_song',
         'song_ended_menu_select_new_song', 'song_ended_menu_select_quit', 'menu_se_retry_highlight_focus',
         'menu_se_newsong_highlight_focus', 'menu_se_quit_highlight_focus', 'create_fail_song_menu',
         'destroy_fail_song_menu', 'fill_song_title_and_completion_details',
         'fail_song_menu_select_retry_song', 'fail_song_menu_select_practice',
         'fail_song_menu_select_tutorial', 'fail_song_menu_select_new_song',
         'fail_song_menu_select_quit', 'create_newspaper_menu',
         'destroy_newspaper_menu', 'np_scroll_text_horizontal', 'np_create_text', 'np_create_options_menu',
         'setup_for_change_section', 'setup_for_change_speed', 'np_scroll_down', 'np_scroll_up', 'scale_textblock',
         'np_2p_hilite_sections', 'np_set_section_color', 'np_2p_flap_wings', 'np_2p_thumb_zoom',
         'np_2p_fade_to_grey', 'np_2p_hilites_p1', 'np_2p_hilites_p2', 'do_achievement_check',
         'create_cash_reward_menu', 'destroy_cash_reward_menu', 'create_deductions_list', 'create_you_get_text',
         'create_encore_confirmation_menu', 'destroy_encore_confirmation_menu', 'ec_yes_highlight_focus',
         'ec_no_highlight_focus', 'encore_play', 'encore_leave', 'encore_crowd_shout', 'ec_raise_fists',
         'ec_raise_headline', 'ec_flashes', 'create_boss_confirmation_screen', 'destroy_boss_confirmation_screen',
         'create_battle_helper_menu', 'destroy_battle_helper_menu', 'battle_helper_continue', 'battle_helper_back',
         'battle_fly_in_anim', 'wait_and_show_ready', 'PreEncore_Crowd_Build_SFX_STOP', 'get_song_end_time',
         'get_song_end_time_for_array', 'summation_career_score', 'create_sponsored_menu', 'destroy_sponsored_menu',
         'create_unlock_menu', 'destroy_unlock_menu', 'create_wuss_out_menu', 'destroy_wuss_out_menu',
         'create_loading_screen', 'destroy_loading_screen', 'kill_gem_scroller', 'kill_start_key_binding',
         'restore_start_key_binding', 'enable_pause', 'disable_pause', 'fadetoblack', 'mark_unsafe_for_shutdown',
         'menu_song_complete_sound',
         # Co-op career flow scripts (docs/CAREER.md).
         'create_mp_select_difficulty_menu', 'coop_career_check_for_beat_game',
         'coop_career_find_newspaper_successor', 'coop_career_autosave_or_setlist',
         'coop_career_autosave_venue_select', 'coop_career_select_difficulty_flow_state_func',
         'coop_career_select_controller_flow_state_func', 'create_beat_game_menu',
         'destroy_beat_game_menu', 'scroll_band_name', 'find_coop_career_unlock_successor',
         'coop_career_fail_song_select_quit', 'coop_career_song_ended_select_quit',
         'create_coop_split_off_flow_for_character_select',
         'create_coop_split_off_flow_for_character_hub',
         'coop_career_delayed_continue', 'coop_career_lefty_flip_func',
         'coop_career_go_to_practice_setup', 'create_choose_part_menu',
         'destroy_choose_part_menu', 'choose_part_menu_select_part',
         'select_instrument_go_back', 'select_instrument_scroll',
         'select_instrument_randomize_bookends', 'create_ready_icons',
         'destroy_ready_icons', 'drop_in_ready_sign', 'drop_out_ready_sign',
         'change_pos_ready_sign', 'create_pause_menu', 'destroy_pause_menu',
         'safe_create_gh3_pause_menu', 'create_gh3_pause_menu',
         'destroy_gh3_pause_menu', 'create_pause_menu_frame',
         'destroy_pause_menu_frame', 'animate_bunny_flame', 'bunny_hover',
         'swap_bunny_flame', 'reset_bunny_alpha', 'menu_flow_go_back',
         'generic_menu_pad_back', 'generic_menu_pad_choose',
         'generic_menu_pad_back_sound', 'generic_menu_pad_choose_sound',
         'generic_menu_pad_up_down_sound',
         'create_lefty_flip_warning_menu', 'destroy_lefty_flip_warning_menu',
         'menu_lefty_flip_warning_select_yes', 'lefty_flip_func',
         'create_calibrate_lag_warning_menu', 'destroy_calibrate_lag_warning_menu',
         'menu_calibrate_lag_warning_select_yes',
         'restart_warning_select_restart', 'quit_warning_select_quit',
         'start_song', 'start_encore', 'restart_song',
         'create_unlock_menu', 'destroy_unlock_menu', 'unlock_guitar_hover', 'unlock_twinkle_anim',
         'find_unlocked_guitar_info_by_id', 'get_instrument_name_and_index',
         'create_character_select_menu',
         'destroy_character_select_menu',
         'cs_go_back',
         'cs_check_if_new_page',
         'cs_scroll_up_or_down',
         'cs_rotate_hilites_p1',
         'cs_rotate_hilites_p2',
         'get_valid_character_index_reverse',
         'get_valid_character_index',
         'character_select_choose',
         'cs_load_characters',
         'cs_reset_selectables',
         'cs_set_containers_above_or_below',
         'cs_get_total_guitarists',
         'character_select_menu_highlight_name',
         'create_character_hub_menu',
         'destroy_character_hub_menu',
         'set_character_hub_dirty',
         'do_character_hub_dirty',
         'character_hub_highlighter',
         'character_hub_generic_sound',
         'character_hub_select_play_show',
         'character_hub_select_the_store',
         'character_hub_select_change_outfit',
         'character_hub_select_change_guitar',
         'character_hub_go_back',
         'setup_character_hub',
         'shut_down_character_hub',
         'create_select_outfit_menu',
         'destroy_select_outfit_menu',
         'scale_outfit_select_menu',
         'select_outfit_go_back',
         'os_scroll_up_or_down',
         'select_outfit_choose',
         'select_outfit_create_style_menu',
         'destroy_select_style_menu',
         'select_outfit_style_highlight',
         'select_outfit_style_choose',
         'create_select_guitar_menu',
         'destroy_select_guitar_menu',
         'create_select_bass_menu',
         'guitar_select_camera_morph',
         'guitar_select_exit_camera_morph',
         'wait_for_guitar_select_exit_camera',
         'gs_scroll_up_or_down',
         'select_guitar_go_back',
         'select_guitar_choose',
         'select_guitar_get_first_guitar_brand_in_list',
         'select_guitar_get_available_index_from_total_index',
         'select_guitar_create_finish_menu',
         'select_guitar_go_back_from_finish_menu',
         'select_guitar_finish_highlight',
         'select_guitar_finish_choose',
         'build_gs_available_guitar_array',
         'create_select_guitar_finish_menu',
         'destroy_select_guitar_finish_menu',
         'finish_select_highlight',
         'create_select_venue_menu',
         'destroy_select_venue_menu',
         'venue_go_back',
         'venue_focus',
         'venue_scroll_down',
         'venue_scroll_up',
         'select_venue_choose_venue',
         'create_detailed_stats_menu',
         'destroy_detailed_stats_menu',
         'add_basic_stats_desc',
         'add_basic_stats',
         'get_highest_lowest_stats',
         'add_section_stats_and_desc',
         'detailed_stats_create_container',
         'add_text_to_column',
         'get_section_stats',
         'menu_detailed_stats_move_screen_down',
         'menu_detailed_stats_move_screen_up',
         'menu_ds_scroll_all',
         'menu_ds_scroll_background',
         'menu_detailed_stats_add_paper_sprites',
         'add_divider_graphic',
         'create_quit_warning_menu',
         'destroy_quit_warning_menu',
         'quit_warning_select_quit',
         'create_restart_warning_menu',
         'destroy_restart_warning_menu',
         'restart_warning_select_restart',
         'create_practice_warning_menu',
         'destroy_practice_warning_menu',
         'practice_warning_menu_select_cancel',
         'practice_warning_menu_select_practice',
         'create_no_band_menu',
         'destroy_no_band_menu',
         'menu_no_band_continue_highlight',
         'create_pause_menu',
         'destroy_pause_menu',
         'create_pause_menu_frame',
         'destroy_pause_menu_frame',
         'safe_create_gh3_pause_menu',
         'create_gh3_pause_menu',
         'animate_bunny_flame',
         'bunny_hover',
         'swap_bunny_flame',
         'reset_bunny_alpha',
         'create_lefty_flip_warning_menu',
         'destroy_lefty_flip_warning_menu',
         'menu_lefty_flip_warning_select_yes',
         'create_calibrate_lag_warning_menu',
         'destroy_calibrate_lag_warning_menu',
         'menu_calibrate_lag_warning_select_yes',
         'lefty_flip_func',
         'main_menu_career_flow_state_func',
         'main_menu_get_any_band_names_exist',
         'create_popup_warning_menu',
         'destroy_popup_warning_menu',
         'create_popup_warning_text',
         'create_popup_warning_menu_option',
         'create_popup_warning_menu_options',
         'menu_popup_focus',
         'menu_popup_unfocus',
         'create_play_song_menu',
         'destroy_play_song_menu',
         'gh3_start_pressed',
         'destroy_popup_warning_menu',
         'destroy_loading_screen_spawned',
         'destroy_loading_screen_finish',
         'memcard_sequence_begin_autosave',
         'memcard_sequence_cleanup_generic',
         'waitandfinishautosave',
         # PS2 memory-card dialogs (ps2_trcs_menu.qb.q, localize_ps2_strings.qb.q).
         'create_ps2_saveload_screen',
         'destroy_ps2_saveload_screen',
         'create_ps2_trc_menu',
         'destroy_ps2_trc_menu',
         'menu_ps2_trc_highlight_yes',
         'menu_ps2_trc_highlight_no',
         'get_string_ps2',
         'xenon_singleplayer_session_complete_uninit',
         'set_store_came_from_p1_career',
         'quickplay_start_song', 'quickplay_song_select_quit', 'quickplay_go_to_practice_setup',
         'get_total_num_venues', 'get_valid_venue_index',
         'menu_top_rockers_check_for_new_top_score', 'menu_top_rockers_create_poster',
         'menu_top_rockers_create_paper', 'menu_top_rockers_create_continue_button',
         'menu_top_rockers_init_band_name_creation', 'menu_tr_get_band_name_text',
         'menu_tr_refresh_band_name', 'menu_tr_confirm_band_name',
         'menu_tr_change_character_up', 'menu_tr_change_character_down',
         'menu_tr_band_advance_pointer', 'menu_tr_band_retreat_pointer',
         'menu_tr_change_character',
         'GH3_SFX_Encore_Accept',
         'GH3_SFX_Encore_Decline']
# Globals a host or a script may select by name at run time.
EXTRA_GLOBALS = [
                 # PS2 CHECKING/SAVING/LOADING/SUCCESS/error dialog strings
                 # (cgen/localize_ps2_strings.qb.q) passed to the dialog scripts.
                 'string_ps2_CHECKING', 'string_ps2_SAVING', 'string_ps2_SAVE_SUCCESSFUL',
                 'string_ps2_LOADING', 'string_ps2_LOAD_SUCCESSFUL', 'string_ps2_MEMORY_CARD_ERROR',
                 'string_ps2_RETRY', 'string_ps2_CONTINUE', 'string_ps2_CANCEL',
                 'career_hud_2d_elements', 'coop_career_hud_2d_elements', 'faceoff_hud_2d_elements',
                 'battle_hud_2d_elements', 'player1_status', 'player2_status', 'health_scale',
                 'default_songtagswithdifficulty',
                 'Cheat_AirGuitar', 'cheat_performancemode', 'Cheat_Hyperspeed', 'cheat_nofail', 'cheat_easyexpert',
                 'Cheat_PrecisionMode', 'Cheat_LargeGems', 'loaded_body_paks', 'loaded_anim_paks',
                 'loaded_instrument_paks', 'loaded_body_paks_ref_counts', 'loaded_anim_paks_ref_counts',
                 'loaded_instrument_paks_ref_counts', 'loaded_body_heaps', 'loaded_anim_heaps',
                 'loaded_instrument_heaps', 'Free_Guitars', 'Free_Basses', 'Bonus_Guitars', 'Bonus_Basses',
                 'musician_instrument', 'guitarist_body_pak_file', 'guitarist_anim_pak_file',
                 'guitarist_instrument_pak_file', 'bassist_body_pak_file', 'bassist_anim_pak_file',
                 'bassist_instrument_pak_file', 'vocalist_body_pak_file', 'vocalist_anim_pak_file',
                 'vocalist_instrument_pak_file', 'drummer_body_pak_file', 'drummer_anim_pak_file',
                 'drummer_instrument_pak_file', 'guitarist_static_tree', 'vocalist_static_tree',
                 'drummer_static_tree', 'generic_static_tree',
                 'null_flow_state', 'main_menu_fs',
                 'career_choose_band_fs', 'career_enter_band_name_fs', 'career_no_band_fs',
                 'career_select_difficulty_fs', 'career_select_character_fs', 'career_character_hub_fs',
                 'career_select_venue_fs', 'career_setlist_fs', 'career_battle_help_fs',
                 'career_play_song_fs', 'career_newspaper_fs', 'career_cash_reward_fs',
                 'career_encore_confirmation_fs', 'career_boss_wuss_out_fs', 'career_fail_song_fs',
                 'career_song_ended_fs', 'career_unlock_1_fs', 'career_unlock_2_fs',
                 'career_sponsored_fs', 'career_movie_fs', 'career_autosave_fs',
                 'career_autosave_boss_confirmation_fs', 'career_battle_help_boss_confirmation_fs',
                 'career_detailed_stats_fs', 'career_beat_game_fs', 'career_quit_warning_fs',
                 'career_pause_fs', 'career_restart_warning_fs', 'career_practice_warning_fs',
                 'career_select_outfit_fs', 'career_select_style_fs', 'career_select_guitar_fs',
                 'career_select_guitar_finish_fs', 'career_calibrate_autosave_fs',
                 'career_pause_options_fs', 'career_audio_settings_fs', 'career_video_settings_fs',
                 'career_controller_settings_fs', 'career_lefty_flip_warning',
                 'career_calibrate_lag_warning', 'career_controller_settings_calibrate_lag_warning',
                 'career_calibrate_lag_fs', 'career_credits_autosave_fs',
                 'calibrate_whammy_bar_fs', 'calibrate_star_power_trigger_fs',
                 'debug_menu_fs', 'store_fs', 'options_select_option_fs',
                 'coop_career_select_controllers_fs', 'coop_career_choose_band_fs',
                 'coop_career_enter_band_name_fs', 'coop_career_no_band_fs',
                 'coop_career_select_difficulty_fs', 'coop_career_split_off_flow_for_character_select_fs',
                 'coop_career_character_select_fs', 'coop_career_split_off_flow_for_character_hub_fs',
                 'coop_career_character_hub_fs', 'coop_career_select_outfit_fs',
                 'coop_career_select_style_fs', 'coop_career_select_guitar_fs',
                 'coop_career_select_bass_fs', 'coop_career_select_guitar_finish_fs',
                 'coop_career_select_venue_fs', 'coop_career_setlist_fs', 'coop_career_choose_part_fs',
                 'coop_career_play_song_fs', 'coop_career_beat_game_fs', 'coop_career_pause_fs',
                 'coop_career_pause_options_fs', 'coop_career_restart_warning_fs',
                 'coop_career_quit_warning_fs', 'coop_career_controller_settings_fs',
                 'coop_career_audio_settings_fs', 'coop_career_video_settings_fs',
                 'coop_career_lefty_flip_warning', 'coop_career_controller_settings_lefty_flip_warning',
                 'coop_career_calibrate_lag_warning',
                 'coop_career_controller_settings_calibrate_lag_warning',
                 'coop_career_calibrate_autosave_fs', 'coop_career_calibrate_lag_fs',
                 'coop_career_fail_song_fs', 'coop_career_song_ended_fs',
                 'coop_career_practice_warning_fs', 'coop_career_newspaper_fs',
                 'coop_career_cash_reward_fs', 'coop_career_autosave_fs',
                 'coop_career_detailed_stats_fs', 'coop_career_sponsored_fs',
                 'coop_career_movie_fs', 'coop_career_unlock_1_fs', 'coop_career_unlock_2_fs',
                 'coop_career_encore_confirmation_fs',
                 'quickplay_select_difficulty_fs', 'quickplay_setlist_fs', 'quickplay_play_song_fs',
                 'quickplay_pause_fs', 'quickplay_pause_options_fs', 'quickplay_restart_warning_fs',
                 'quickplay_controller_settings_fs', 'quickplay_practice_warning_fs',
                 'quickplay_audio_settings_fs', 'quickplay_video_settings_fs',
                 'quickplay_lefty_flip_warning', 'quickplay_calibrate_lag_warning',
                 'quickplay_calibrateautosave_fs', 'quickplay_calibrate_lag_fs',
                 'quickplay_fail_song_fs', 'quickplay_song_ended_fs', 'quickplay_quit_warning_fs',
                 'quickplay_win_song_fs', 'quickplay_tryagainautosave_fs',
                 'quickplay_detailed_stats_fs', 'quickplay_toprockers_fs', 'quickplay_autosave_fs',
                 'practice_end_time', 'review_string_3star', 'review_string_4star', 'review_string_5star',
                 'g_ec_balloons_pos_left', 'g_ec_balloons_pos_right',
                 'generic_select_monitor_p1_changed', 'generic_select_monitor_p2_changed',
                 'g_hub_created', 'g_hub_characters_dirty', 'g_hub_destroy', 'g_hub_helpers_created',
                 'g_cs_safe_to_scroll_p1', 'g_cs_safe_to_scroll_p2', 'g_cs_scroll_ready_p1',
                 'g_cs_scroll_ready_p2', 'g_cs_choose_ready_p1', 'g_cs_choose_ready_p2',
                 'g_cs_jumped_p1', 'g_cs_jumped_p2', 'g_character_select_icon_index_p1',
                 'g_character_select_icon_index_p2', 'cs_total_guitarists_p1', 'cs_total_guitarists_p2',
                 'character_select_highlighted_character_p1', 'character_select_highlighted_character_p2',
                 'guitar_select_available_guitar_array', 'guitar_select_available_bass_array',
                 'guitar_select_guitar_indeces', 'guitar_select_bass_indeces',
                 'guitar_select_highlighted_guitar_p1', 'guitar_select_highlighted_guitar_p2',
                 'guitar_select_old_guitar_p1', 'guitar_select_old_guitar_p2',
                 'g_old_selected_guitar_index_p1', 'g_old_selected_guitar_index_p2',
                 'using_guitar_select_camera', 'lock_guitar_select_camera',
                 'guitar_select_camera_changing', 'gs_instrument_blurb_text',
                 'gplayer1_selected_guitar', 'gplayer1_selected_bass',
                 'generic_select_monitor_p1_changed']
# Strings a host passes to a script: a script argument must point into the blob.
HOST_STRINGS = {'port_player_text_p1': b'p1'}

NONE, INT, FLOAT, NAME, STRING, PAIR, STRUCT, ARRAY, VECTOR, WSTRING, GLOBALREF, OTHER = range(12)

(RET, CONST, PARAM, GLOBAL, MEMBER, MEMBER_DYN, BIN, NOT, ARG_NAMED, ARG_ANON, ARG_SPREAD, ARG_ALL, CFUNC, CALL,
 SET, JMP, JFALSE, FLAG, UNSUPPORTED, MARK, RET_ARGS, MAKE_STRUCT, MAKE_ARRAY, INDEX, UNUSED, MEMCALL, ALL_STRUCT,
 GLOBAL_DYN, LOOP_BEGIN, REPEAT, SWITCH_SET, SWITCH_EQ, RANDOM, RANGE, CALL_DYN, PARAM_OPT, ARRAY_ITEM) = range(37)

# The ids must match qb.blood.
CFUNCS = [
          'GetSongTimeMs', 'ExtendCrc', 'ScreenElementExists', 'DoScreenElementMorph', 'WaitOneGameFrame', 'wait',
          'GotParam', 'CreateScreenElement', 'DestroyScreenElement', 'SetScreenElementProps', 'change',
          'GetArraySize', 'AddParams', 'StructureContains', 'FormatText', 'GetScreenElementDims',
          'UpdateScoreFastInit', 'UpdateScoreFastPerFrame', 'UpdateNixie', 'wait_for_correct_frame_cfunc',
          'GetScreenElementProps', 'spawnscriptnow', 'KillSpawnedScript', 'SoundEventFast',
          'KillPulsateStarPowerBulbs', 'GetGlobalTags', 'SetGlobalTags', 'SetMenuAutoRepeatTimes', 'IsPS2', 'IsPS3',
          'IsXenon', 'SetSoundBussParams', 'SoundBussUnlock', 'SoundBussLock', 'SetMenuMusicVolume', 'c_UnPauseGame',
          'SetSpawnInstanceLimits', 'RunScriptOnScreenElement', 'LaunchEvent', 'DeRegisterAtoms', 'RegisterAtoms',
          'SetSoundParams', 'gettags', 'GetScreenElementPosition', 'SetScreenElementLock', 'GetLanguage',
          'SetStereoSound', 'SetScreen', 'SetProgressive', 'IsGuitarController', 'IsPAL', 'AddArrayElement',
          'RemoveArrayElement', 'SetArrayElement', 'ArrayContains', 'GetNextArrayElement', 'mod',
          'GetUpperCaseString', 'GetPlatform', 'GetRandomValue', 'English', 'French', 'German', 'Spanish', 'Italian',
          'GlobalExists', 'ScriptExists', 'CheckSumEquals', 'ScriptAssert', 'GetStartTime', 'StringRemove',
          'AppendSuffixToChecksum', 'GetRandomArrayElement', 'GetScreenElementChildren', 'PushGlobalTags',
          'PopGlobalTags', 'store_prune_guitar_finishes', 'create', 'kill', 'unpausespawnedscript',
          'SpawnScriptLater', 'ViewportExists', 'SetViewportProperties', 'SetScreenMode',
          'SetSearchAllAssetContexts', 'PrepassViewportExists', 'CompositeObjectExists', 'GetPakManCurrentName',
          'GetPakManCurrent', 'KillCamAnim', 'PlayIGCCam', 'ccam_domorph', 'LoadPak', 'UnLoadPak',
          'WriteAchievements', 'EnableLightGroup', 'DisableLightGroup', 'ResetWaypoints', 'ClearCrowdModelCams',
          'EnableMenuMusic', 'EnableUserMusic', 'StopSound', 'StopSoundEvent', 'StopSoundStream',
          'PreloadChecksumStream', 'PreLoadStreamDone', 'StartPreloadedStream', 'IsSoundStreamPlaying',
          'IsSoundEventPlaying', 'PreLoadSoundStream', 'LoadMoreMenuMusic', 'MenuMusicPreloaded', 'playsound',
          'LoadFSB', 'UnLoadFSB', 'SongUnLoadFSB', 'GetWaypointPos', 'GetWaypointDir', 'DoesWayPointExist',
          'WaitUnloadPak', 'BCSND_UpdateSound', 'GetContentFolderIndexFromFile', 'ClearEventHandlerGroup',
          'CreateCompositeObject', 'DestroyViewportTextureOverride', 'HideObjectByType', 'ScreenFX_AddFXInstance',
          'ScreenFX_ClearFXInstances', 'ScreenFX_UpdateFXInstanceParams', 'screenFX_FXInstanceExists',
          'LightShow_UpdateLightingTweaks', 'UpdateAtmosphere', 'PendingPakManLoads', 'SetPakManCurrent',
          'StringToCharArray', 'LoadSound', 'GetTrueStartTime', 'StringRemoveTrailingWhitespace', 'CasttoInteger',
          'GetLocalSystemTime', 'NetSessionFunc', 'printscriptinfo', 'GetHeldPattern', 'GuitarGetAnalogueInfo',
          'ControllerMake', 'KeyOffAllSfx', 'obj_getid', 'SetActiveCamera',
          'HACK_ps2_get_saveload_successor_checksum', 'HACK_ps2_set_saveload_successor_checksum',
          'MenuMusicUniqueId', 'PlayMovie', 'KillMovie', 'IsMoviePlaying', 'PauseMovie', 'ResumeMovie',
          'GetButtonsPressed', 'domorph', 'MathFloor', 'PushAssetContext', 'PopAssetContext', 'StartRendering_C',
          'StopRendering_C', 'ClearSceneGraph', 'ResetPulseEvents', 'setsoundbusseffects', 'OpenContentFolder',
          'CloseContentFolder', 'GetContentFolderState', 'PreLoadMovie', 'StartPreLoadedMovie', 'isMoviePreLoaded',
          'WasMovieAborted', 'SeekMovie', 'StopLoopingAndFinishMovie', 'notcd', 'GetDisplaySettings', 'GetHeapSize',
          'memdeleteheap', 'meminitheap', 'CreatePakManMap', 'DestroyPakManMap', 'ExistsPakManMap', 'MemPushContext',
          'MemPopContext', 'PushMemProfile', 'PopMemProfile', 'TerminateObjectsScripts', 'StringLength',
          'PermuteArray', 'StopSoundsByBuss', 'GameIsPaused', 'c_PauseGame', 'RequireParams', 'updateatoms',
          'GetGameProfileSetting', 'GetLowerCaseString', 'MangleChecksums', 'MathPow', 'Atan2', 'StopStream',
          'SetPakManCurrentBlock', 'GetProgressionGlobals', 'ResolveScreenElementID', 'MathMin',
          'load_songqpak', 'get_song_rhythm_track_cfunc',
          'select_guitar_build_brand_array', 'select_guitar_build_finish_array',
          'proj_gh3c_build_gs_available_guitar_array_last_loop', 'SetProgressionDifficulty',
          'DisplayLoadingScreen', 'hideloadingscreen', 'OnExitRun', 'getsingletag',
          'ccam_waitmorph', 'ccam_freeze', 'SetPS2DOFZ', 'ScreenFX_RemoveFXInstance',
          'SetShadowDirFromLight', 'ShowStencilShadow', 'HideStencilShadow']
# token -> (operator id of qb.blood, precedence: the table at 0x32e2a0 that sSameOrLowerPrecedence reads)
BINARY = {0x0B: (0, 98), 0x0A: (1, 98), 0x0D: (2, 99), 0x0C: (3, 99), 0x07: (4, 76), 0x4C: (5, 76), 0x12: (6, 80),
          0x13: (7, 79), 0x14: (8, 78), 0x15: (9, 77), 0x33: (10, 60), 0x32: (11, 58)}
OR = 11

NEWLINE = (0x01, 0x02)
END_OF_BLOCK = (0x26, 0x27, 0x28, 0x21, 0x48, 0x24, 0x3D, 0x3E, 0x3F, 0x49)
RANDOMS = {0x2F: 0, 0x37: 1, 0x40: 2, 0x41: 3}
MAX_LEVELS = 6


class Unsupported(Exception):
    pass


# Game-mode name globals the engine start-up defines and some scripts read
# with `$p2_career` (menu_select_difficulty.qb.q:49) rather than the bare name.
ENGINE_GLOBALS = {
    'p1_career': 'p1_career', 'p2_career': 'p2_career', 'p1_quickplay': 'p1_quickplay',
    'p2_coop': 'p2_coop', 'p2_faceoff': 'p2_faceoff', 'p2_pro_faceoff': 'p2_pro_faceoff',
    'p2_battle': 'p2_battle',
}


class Disc:
    """Every script and global of qb.pak, by QbKey."""

    def __init__(self, expanded):
        self.names = qb.load_names(expanded)
        self.scripts, self.globals = {}, {}
        for name, value in ENGINE_GLOBALS.items():
            self.globals[pak.qbkey(name)] = (NAME, pak.qbkey(value))
        # qb.pak holds the scripts; the global zone's .sqb file holds
        # LoadCheatSFX (and CheatSFXLoaded) which create_cheats_menu calls.
        for path, exts in ((f'{expanded}/pak/qb.pak.ps2', ('.qb',)),
                           (f'{expanded}/zones/global/global.pak.ps2', ('.sqb',))):
            for ext, _name, _keys, data in pak.read_pak(path):
                if ext in exts:
                    self.read(data)

    def read(self, data):
        q = qb.Qb(data, self.names)
        p = 28
        while p < len(data):
            typ, key, _file, v, _next = struct.unpack_from('<5I', data, p)
            kind = qb.SECTION[typ >> 16]
            if kind == 'script':
                _crc, size, packed = struct.unpack_from('<3I', data, v)
                body = data[v + 12:v + 12 + packed]
                self.scripts[key] = body if packed == size else qb.unlzss(body, size)
                p = (v + 12 + packed + 3) & ~3
            else:
                self.globals[key] = value(data, kind, v)
                p += 20
                if kind not in ('int', 'float', 'name', 'strptr'):
                    p = q.end(kind, v)

    def name(self, key):
        return self.names.name(key)


def value(d, kind, v):
    """A value as (kind, ...)."""
    if kind == 'int':
        return (INT, v)
    if kind == 'float':
        return (FLOAT, v)
    if kind == 'name':
        return (NAME, v)
    if kind == 'strptr':
        return (GLOBALREF, v)
    if kind == 'string':
        return (STRING, d[v:d.index(b'\0', v)])
    if kind == 'wstring':
        end = v
        while d[end:end + 2] != b'\0\0':
            end += 2
        return (WSTRING, d[v:end])
    if kind == 'pair':
        return (PAIR, *struct.unpack_from('<2I', d, v + 4))
    if kind == 'vector':
        return (VECTOR, [(0, (FLOAT, x)) for x in struct.unpack_from('<3I', d, v + 4)])
    if kind == 'struct':
        return (STRUCT, struct_fields(d, v))
    if kind == 'array':
        return (ARRAY, [(0, x) for x in array_items(d, v)])
    return (OTHER,)


def array_items(d, p):
    typ = struct.unpack_from('<I', d, p)[0]
    if typ == qb.FLOATS:  # an empty array
        return []
    kind = qb.SECTION[typ >> 16]
    n, at = struct.unpack_from('<2I', d, p + 4)
    words = [at] if n == 1 else struct.unpack_from(f'<{n}I', d, at)
    return [value(d, kind, w) for w in words]


def struct_fields(d, p):
    if struct.unpack_from('<I', d, p)[0] != qb.STRUCT_HEADER:
        raise ValueError(f'no struct header at {p:#x}')
    fields, p = [], struct.unpack_from('<I', d, p + 4)[0]
    while p:
        typ, key, v, following = struct.unpack_from('<4I', d, p)
        fields.append((key, value(d, qb.STRUCT_ITEM[typ], v)))
        p = following
    return fields


def tokens(code):
    """[(opcode, operand, offset)], up to and with endscript."""
    out, p = [], 0
    while p < len(code):
        at, op, arg = p, code[p], None
        p += 1
        if op == 0x02:
            p += 4
        elif op in (0x16, 0x17, 0x1A, 0x2E):
            arg = struct.unpack_from('<I', code, p)[0]
            p += 4
        elif op in (0x1B, 0x1C):
            n = struct.unpack_from('<I', code, p)[0]
            arg = code[p + 4:p + 4 + n]
            arg = arg.rstrip(b'\0') if op == 0x1B else arg[:-2]
            p += 4 + n
        elif op == 0x1E:
            arg = struct.unpack_from('<3I', code, p)
            p += 12
        elif op in RANDOMS:
            # Weights, then for each alternative where it starts, counted from
            # the end of that offset.
            n = struct.unpack_from('<I', code, p)[0]
            weights = struct.unpack_from(f'<{n}H', code, p + 4)
            starts = p + 4 + 2 * n
            targets = [starts + 4 * i + 4 + struct.unpack_from('<I', code, starts + 4 * i)[0] for i in range(n)]
            arg = (weights, targets)
            p = starts + 4 * n
        elif op == 0x1F:
            arg = struct.unpack_from('<2I', code, p)
            p += 8
        elif op in (0x27, 0x47, 0x48, 0x49):
            n = 2 if op == 0x27 else 1
            arg = struct.unpack_from(f'<{n}H', code, p)
            p += 2 * n
        elif op == 0x4A:
            n = struct.unpack_from('<H', code, p)[0]
            p = (p + 2 + 3) & ~3
            arg = struct_fields(code[p:p + n], 0)
            p += n
        elif op not in (0x00, 0x01, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x12,
                        0x13, 0x14, 0x15, 0x20, 0x21, 0x22, 0x24, 0x25, 0x26, 0x28, 0x29, 0x2C, 0x2D, 0x30, 0x32,
                        0x33, 0x38, 0x39, 0x3C, 0x3D, 0x3E, 0x3F, 0x42, 0x4B, 0x4C):
            raise Unsupported(f'opcode {op:#x} at {at:#x}')
        out.append((op, arg, at))
        if op == 0x24:
            return out
    raise ValueError('no endscript')


class Compiler:
    def __init__(self, disc):
        self.disc = disc
        self.code, self.consts, self.fields, self.strings = [], [], [], bytearray()
        self.const_index = {}
        self.scripts, self.queue = {}, []
        self.globals, self.global_queue = {}, []
        self.unsupported = set()
        self.follow = True
        self.in_array = 0
        self.strings_for_host = {}

    # --- data ---

    def words(self, val):
        kind = val[0]
        if kind in (STRING, WSTRING):
            at = len(self.strings)
            self.strings += val[1]
            return (kind, at, len(val[1]))
        if kind in (STRUCT, ARRAY, VECTOR):
            fields = [(key, self.words(v)) for key, v in val[1]]
            at = len(self.fields)
            self.fields += [(key, *w) for key, w in fields]
            for _key, v in val[1]:
                if v[0] in (NAME, GLOBALREF) and v[1] in self.disc.globals:
                    self.need_global(v[1])
            return (kind, at, len(fields))
        return (kind, *(val[1:] + (0, 0))[:2])

    def const(self, val):
        key = repr(val)
        if key not in self.const_index:
            self.const_index[key] = len(self.consts)
            self.consts.append(self.words(val))
        return self.const_index[key]

    def need_global(self, key):
        # A global qb.pak does not have (another file's, or the engine's) is
        # left out: reading it is an error at run time.
        if key not in self.globals and key in self.disc.globals:
            self.globals[key] = None
            self.global_queue.append(key)

    def need_script(self, key):
        if not self.follow:
            return 0
        if key not in self.scripts:
            self.scripts[key] = len(self.scripts)
            self.queue.append(key)
        return self.scripts[key]

    # --- tokens ---

    def peek(self, ahead=0):
        return self.tok[min(self.pos + ahead, len(self.tok) - 1)][0]

    def take(self, op=None):
        t = self.tok[self.pos]
        if op is not None and t[0] != op:
            raise Unsupported(f'expected opcode {op:#x}, found {t[0]:#x} at {t[2]:#x}')
        self.pos += 1
        return t

    def skip_newlines(self):
        while self.peek() in NEWLINE:
            self.pos += 1

    def skip_separators(self):
        while self.peek() in NEWLINE + (0x09,):
            self.pos += 1

    def emit(self, op, arg=0):
        self.code.append([op, arg])
        return len(self.code) - 1

    def here(self):
        return len(self.code)

    def param_name(self):
        """After the 0x2D of <name>."""
        return self.take(0x16)[1]

    # --- expressions ---

    def struct_value(self):
        """After the { of a struct written with expressions."""
        self.emit(MARK)
        self.arguments(braces=1)
        self.take(0x04)
        self.emit(MAKE_STRUCT)

    def array_value(self):
        """After the [ of an array."""
        self.emit(MARK)
        self.in_array += 1
        while True:
            self.skip_separators()
            if self.peek() == 0x06:
                break
            self.expression()
            self.emit(ARRAY_ITEM)
        self.in_array -= 1
        self.take()
        self.emit(MAKE_ARRAY)

    def operand(self, members=True):
        op, arg, at = self.take()
        indexable = False
        if op == 0x0E:
            self.parens += 1
            self.skip_newlines()
            if self.starts_command():
                self.command()
                self.emit(FLAG)
            else:
                self.expression()
            self.skip_newlines()
            self.take(0x0F)
            self.parens -= 1
            indexable = True
        elif op == 0x39:
            self.operand()
            self.emit(NOT)
        elif op == 0x17:
            self.emit(CONST, self.const((INT, arg)))
        elif op == 0x1A:
            self.emit(CONST, self.const((FLOAT, arg)))
        elif op == 0x1B:
            self.emit(CONST, self.const((STRING, arg)))
        elif op == 0x1C:
            self.emit(CONST, self.const((WSTRING, arg)))
        elif op == 0x1E:
            self.emit(CONST, self.const((VECTOR, [(0, (FLOAT, x)) for x in arg])))
        elif op == 0x1F:
            self.emit(CONST, self.const((PAIR, *arg)))
        elif op == 0x4A:
            self.emit(CONST, self.const((STRUCT, arg)))
        elif op == 0x16:
            self.emit(CONST, self.const((NAME, arg)))
            # `(name[i])` indexes a global; elsewhere `name [..]` is two arguments.
            indexable = self.parens > 0
        elif op == 0x2D:
            self.emit(PARAM, self.param_name())
            indexable = True
        elif op == 0x2C:
            self.emit(ALL_STRUCT)
        elif op == 0x03:
            self.struct_value()
        elif op == 0x05:
            self.array_value()
        elif op in (0x30, 0x38):
            self.operand()
            self.emit(RANGE, 1 if op == 0x38 else 0)
        elif op in RANDOMS:
            self.random(RANDOMS[op], arg, self.random_value)
        elif op == 0x4B:
            indexable = True
            if self.peek() == 0x2D:
                self.take()
                self.emit(PARAM, self.param_name())
                self.emit(GLOBAL_DYN)
            else:
                key = self.take(0x16)[1]
                self.need_global(key)
                self.emit(GLOBAL, key)
        else:
            raise Unsupported(f'opcode {op:#x} in a value at {at:#x}')
        while members:
            if self.peek() == 0x08:
                self.take()
                if self.peek() == 0x16:
                    self.emit(MEMBER, self.take()[1])
                else:
                    self.operand(members=False)
                    self.emit(MEMBER_DYN)
                indexable = True
            elif self.peek() == 0x05 and indexable:
                self.take()
                self.skip_newlines()
                self.expression()
                self.skip_newlines()
                self.take(0x06)
                self.emit(INDEX)
            else:
                return

    def negative_literal(self, op, arg):
        """A negative number token written straight after a value, as in
        `( <x> -1)`. Script::Evaluate 0x286c30 and 0x286c94 turn it into a
        subtraction of the positive number: Input('-') then Input(abs)."""
        if op == 0x17:
            v = arg - 0x100000000 if arg & 0x80000000 else arg
            return (INT, -v) if v < 0 else None
        if op == 0x1A:
            v = struct.unpack('<f', struct.pack('<I', arg))[0]
            if v >= 0.0:
                return None
            return (FLOAT, struct.unpack('<I', struct.pack('<f', -v))[0])
        return None

    def expression(self, floor=0):
        if self.peek() == 0x39:
            self.take()
            self.expression(BINARY[0x07][1])
            self.emit(NOT)
        else:
            self.operand()
        self.expression_tail(floor)

    def expression_tail(self, floor):
        """The operator loop after a value is already on the stack."""
        while True:
            op, arg, _at = self.tok[min(self.pos, len(self.tok) - 1)]
            neg = self.negative_literal(op, arg) if self.in_array == 0 else None
            if neg is not None:
                # Implied subtraction, same precedence as `-`. The positive
                # number starts the right-hand side, so `25 -30 * x` is
                # 25 - (30 * x), not (25 - 30) * x (calibrate line_rot 55).
                prec = BINARY[0x0A][1]
                if prec <= floor:
                    return
                self.pos += 1
                self.emit(CONST, self.const(neg))
                self.expression_tail(prec)
                self.emit(BIN, 1)
                continue
            look = 0
            while self.peek(look) in NEWLINE:
                look += 1
            found = BINARY.get(self.peek(look))
            if not found or found[1] <= floor:
                return
            self.pos += look + 1
            self.skip_newlines()
            if found[0] >= 10 and self.peek() == 0x16 and self.peek(1) in (0x16, 0x2D):
                self.command()
                self.emit(FLAG)
                self.emit(BIN, found[0])
                continue
            self.expression(found[1])
            self.emit(BIN, found[0])

    # --- Random ---

    def random(self, kind, arg, compile_one):
        """After a Random token: each alternative ends with a jump past the
        block, except the last."""
        weights, targets = arg
        offsets = {t[2]: i for i, t in enumerate(self.tok)}
        starts = [offsets[t] for t in targets]
        jumps = [self.tok[s - 1] for s in starts[1:]]
        if any(j[0] != 0x2E for j in jumps):
            raise Unsupported('a Random alternative does not end in a jump')
        ends = {j[2] + 5 + j[1] for j in jumps}
        if len(ends) != 1:
            raise Unsupported('Random alternatives that do not end together')
        end = offsets[ends.pop()]
        self.emit(RANDOM, kind << 16 | len(weights))
        table = [self.emit(w) for w in weights]
        outer, leave = self.tok, []
        for i, start in enumerate(starts):
            stop = starts[i + 1] - 1 if i + 1 < len(starts) else end
            self.code[table[i]][1] = self.here()
            self.tok, self.pos = outer[:stop] + [(0x24, None, outer[stop][2])], start
            compile_one()
            if self.peek() != 0x24 or self.pos != stop:
                raise Unsupported(f'a Random alternative is not used up at {self.tok[self.pos][2]:#x}')
            if i + 1 < len(starts):
                leave.append(self.emit(JMP))
        self.tok, self.pos = outer, end
        for jump in leave:
            self.code[jump][1] = self.here()

    def random_value(self):
        self.skip_newlines()
        self.expression()
        self.skip_newlines()

    # --- statements ---

    def arguments(self, braces=0):
        """The arguments of a command, up to the end of the line. `braces` of 1
        reads the inside of a struct."""
        depth = braces
        while True:
            op = self.peek()
            if op in NEWLINE:
                if not depth:
                    return
                self.take()
            elif op in (0x24, 0x0F):
                return
            elif op == 0x09:
                self.take()
            elif op == 0x03:  # a struct written out, merged into the arguments
                self.take()
                depth += 1
            elif op == 0x04:
                if depth == braces:
                    return
                self.take()
                depth -= 1
            elif op == 0x4A:
                self.emit(CONST, self.const((STRUCT, self.take()[1])))
                self.emit(ARG_SPREAD)
            elif op == 0x2C:
                self.take()
                self.emit(ARG_ALL)
            elif op == 0x16 and self.peek(1) == 0x07:
                key = self.take()[1]
                self.take()
                self.skip_newlines()
                plain = self.peek() == 0x2D
                start = self.here()
                self.operand()
                # `key = <p>` with no `p` passes nothing: displayText relies on it.
                if plain and self.here() == start + 1 and self.code[start][0] == PARAM:
                    self.code[start][0] = PARAM_OPT
                self.emit(ARG_NAMED, key)
            elif op == 0x16 and self.peek(1) == 0x05:
                # `key [a b]` without `=`: the disc scripts write
                # `just [left top]` and `shadow_rgba [0 0 0 255]`; the
                # original argument reader takes the array as the value.
                key = self.take()[1]
                self.operand()
                self.emit(ARG_NAMED, key)
            elif op in RANDOMS:
                _op, arg, _at = self.take()
                self.random(RANDOMS[op], arg, lambda: self.arguments(braces=1))
            elif op == 0x2D and self.peek(2) not in (0x08, 0x05):
                self.operand()
                self.emit(ARG_SPREAD)
            else:
                self.operand()
                self.emit(ARG_ANON)

    def starts_command(self):
        """Inside `(`: is this a command whose result is meant, not a value?"""
        if self.peek() != 0x16:
            return False
        follows = self.peek(1)
        if follows in BINARY or follows in (0x08, 0x05) + NEWLINE:
            return False
        return follows != 0x0F or self.in_condition > 0

    def command(self):
        """A command: a name, a parameter holding one, or `obj:method`."""
        self.emit(MARK)
        if self.peek() in (0x16, 0x2D, 0x4B, 0x0E):
            start, mark = self.pos, len(self.code)
            if self.peek() == 0x16:
                self.take()
            elif self.peek() == 0x2D:
                self.take()
                self.param_name()
            else:
                self.operand()
            member = self.peek() == 0x42
            self.pos = start
            del self.code[mark:]
            if member:
                self.operand()
                self.take(0x42)
                key = 0
                if self.peek() == 0x2D:
                    self.operand()
                else:
                    key = self.take(0x16)[1]
                self.arguments()
                self.emit(MEMCALL, key)
                return
        if self.peek() == 0x2D:
            self.operand()
            self.arguments()
            self.emit(CALL_DYN)
            return
        key = self.take(0x16)[1]
        if key == pak.qbkey('change'):
            # The globals `change` writes must be in the blob.
            look = 0
            while self.peek(look) not in NEWLINE + (0x24,):
                if self.peek(look) == 0x16 and self.peek(look + 1) == 0x07:
                    self.need_global(self.tok[self.pos + look][1])
                elif self.peek(look) == 0x4A:  # the same, packed
                    for field, _value in self.tok[self.pos + look][1]:
                        self.need_global(field)
                look += 1
        self.arguments()
        if key in self.disc.scripts:
            self.emit(CALL, self.need_script(key))
            return
        name = self.disc.name(key)
        # Menu_Music_On calls 0x00cd6205, a truncated checksum of the symbol
        # 0x20cd6205 PreloadRandomMenuSong, to get a stream unique_id. There is
        # no sound stream here: MenuMusicUniqueId returns the menu_music_id
        # global name so the script's stream polling stays harmless.
        if key == 0x00cd6205:
            name = 'MenuMusicUniqueId'
        known = {n.lower(): i for i, n in enumerate(CFUNCS)}
        if name.lower() in known:
            self.emit(CFUNC, known[name.lower()])
        else:
            self.unsupported.add(name)
            self.emit(UNSUPPORTED, key)

    def condition(self):
        self.in_condition += 1
        negate = self.peek() == 0x39 and self.peek(1) in (0x16, 0x2D, 0x4B)
        if negate:
            self.take()
        op, follows = self.peek(), self.peek(1)
        dynamic = op == 0x2D and self.peek(2) not in (*BINARY, *NEWLINE, 0x08, 0x05, 0x0F, 0x24)
        if (op == 0x16 and follows not in BINARY) or dynamic:
            self.command()
            self.emit(FLAG)
        else:
            self.expression()
        if negate:
            self.emit(NOT)
        self.in_condition -= 1

    def check_jump(self, tok, index, target):
        """The disc's own jump offsets must agree with the structure that was parsed."""
        _op, arg, at = tok
        got = at + 1 + 2 * index + arg[index]
        if got != target:
            self.mismatched.append((at, got, target))

    def if_statement(self):
        tok = self.take()
        self.condition()
        branch = self.emit(JFALSE)
        self.block()
        ends, previous = [], tok
        while True:
            t = self.tok[self.pos]
            if t[0] == 0x27:
                self.check_jump(previous, 0, t[2])
                ends.append(self.emit(JMP))
                self.code[branch][1] = self.here()
                self.take()
                previous = t
                self.condition()
                branch = self.emit(JFALSE)
                self.block()
            elif t[0] in (0x26, 0x48):
                self.check_jump(previous, 0, t[2] + 3)
                ends.append(self.emit(JMP))
                self.code[branch][1] = self.here()
                branch = None
                self.take()
                previous = t
                self.block()
            else:
                end = self.take(0x28)
                self.check_jump(previous, 0, end[2] + 1)
                if branch is not None:
                    self.code[branch][1] = self.here()
                for jump in ends:
                    self.code[jump][1] = self.here()
                return

    def statement(self):
        op = self.peek()
        if op in (0x25, 0x47):
            self.if_statement()
        elif op in (0x00, 0x20):  # both are `begin` (docs/FORMATS.md)
            self.loop_statement()
        elif op == 0x22:
            self.take()
            if not self.breaks:
                raise Unsupported('break outside a loop')
            self.breaks[-1].append(self.emit(JMP))
        elif op == 0x29:
            self.take()
            self.emit(MARK)
            self.arguments()
            self.emit(RET_ARGS)
        elif op == 0x3C:
            self.switch_statement()
        elif op in RANDOMS:
            _op, arg, _at = self.take()
            self.random(RANDOMS[op], arg, self.block)
        elif op == 0x16 and self.peek(1) == 0x07:
            key = self.take()[1]
            self.take()
            self.skip_newlines()
            self.expression()
            self.emit(SET, key)
        elif op == 0x2D and self.peek(2) == 0x07:
            self.take()
            key = self.param_name()
            self.take(0x07)
            self.skip_newlines()
            self.expression()
            self.emit(SET, key)
        elif op == 0x2D and self.peek(2) in (0x08, 0x05) and self.assigns():
            raise Unsupported('assignment to a field or an element')
        elif op in (0x16, 0x2D, 0x4B, 0x0E):
            self.command()
        else:
            raise Unsupported(f'statement starting with {op:#x} at {self.tok[self.pos][2]:#x}')

    def assigns(self):
        """Whether an `=` follows the parameter and its fields or index."""
        start, mark = self.pos, len(self.code)
        self.operand()
        found = self.peek() == 0x07
        self.pos = start
        del self.code[mark:]
        return found

    def loop_statement(self):
        self.take()
        level = len(self.breaks)
        if level == MAX_LEVELS:
            raise Unsupported('loops nested too deep')
        self.emit(LOOP_BEGIN, level)
        top = self.here()
        self.breaks.append([])
        self.block()
        self.take(0x21)
        if self.peek() in NEWLINE + (0x24,):
            self.emit(JMP, top)
        else:
            self.expression()
            self.emit(REPEAT, top << 3 | level)
        for jump in self.breaks.pop():
            self.code[jump][1] = self.here()

    def switch_statement(self):
        """Cases are tried in order; `default` matches where it stands. A case
        with no lines of its own shares those of the next."""
        self.take()
        level = self.switches
        if level == MAX_LEVELS:
            raise Unsupported('switches nested too deep')
        self.switches += 1
        self.skip_newlines()
        self.expression()
        self.emit(SWITCH_SET, level)
        self.skip_newlines()
        ends, tests = [], 0
        while self.peek() != 0x3D:
            if self.peek() == 0x49:
                self.take()
            label = self.take()[0]
            if self.peek() == 0x49:
                self.take()
            if label == 0x3E:
                self.skip_newlines()
                self.operand()
                self.emit(SWITCH_EQ, level)
            elif label == 0x3F:
                self.emit(CONST, self.const((INT, 1)))
            else:
                raise Unsupported(f'{label:#x} where a case should be')
            if tests:
                self.emit(BIN, OR)
            tests += 1
            self.skip_newlines()
            if self.peek() == 0x49 and self.peek(1) in (0x3E, 0x3F) or self.peek() in (0x3E, 0x3F):
                continue
            branch = self.emit(JFALSE)
            tests = 0
            self.block()
            if self.peek() != 0x3D:
                ends.append(self.emit(JMP))
            self.code[branch][1] = self.here()
        if tests:
            raise Unsupported('a switch ending in an empty case')
        self.take()
        for jump in ends:
            self.code[jump][1] = self.here()
        self.switches -= 1

    def block(self):
        while True:
            self.skip_newlines()
            if self.peek() in END_OF_BLOCK:
                return
            self.statement()

    def literal_token(self):
        """One literal value token for a script's 0x03 defaults struct."""
        op, arg, at = self.take()
        if op == 0x17:
            return (INT, arg)
        if op == 0x1A:
            return (FLOAT, arg)
        if op == 0x1B:
            return (STRING, arg)
        if op == 0x1C:
            return (WSTRING, arg)
        if op == 0x16:
            return (NAME, arg)
        if op == 0x4B:
            key = self.take(0x16)[1]
            self.need_global(key)
            return (GLOBALREF, key)
        if op == 0x0E:
            self.skip_newlines()
            v = self.literal_token()
            self.skip_newlines()
            self.take(0x0F)
            return v
        if op == 0x03:
            fields = []
            while True:
                self.skip_newlines()
                if self.peek() == 0x04:
                    self.take()
                    return (STRUCT, fields)
                if self.peek() == 0x09:
                    self.take()
                    continue
                key = self.take(0x16)[1]
                self.take(0x07)
                self.skip_newlines()
                fields.append((key, self.literal_token()))
        if op == 0x05:
            items = []
            while True:
                self.skip_newlines()
                if self.peek() == 0x06:
                    self.take()
                    return (ARRAY, [(0, v) for v in items])
                if self.peek() == 0x09:
                    self.take()
                    continue
                items.append(self.literal_token())
        raise Unsupported(f'a defaults struct value starting with {op:#x} at {at:#x}')

    def script(self, key):
        self.tok, self.pos, self.breaks, self.mismatched = tokens(self.disc.scripts[key]), 0, [], []
        self.switches, self.in_condition, self.parens = 0, 0, 0
        entry = self.here()
        self.skip_newlines()
        defaults = []
        if self.peek() == 0x4A:
            defaults = self.take()[1]
        elif self.peek() == 0x03:
            defaults = self.literal_token()[1]
            self.skip_newlines()
        self.block()
        self.take(0x24)
        self.emit(RET)
        if self.mismatched:
            raise Unsupported(f'jumps disagree with the structure: {self.mismatched}')
        return (key, entry, self.const((STRUCT, defaults)))

    def compile(self, roots, extra):
        for name in roots:
            self.need_script(pak.qbkey(name))
        for name in extra:
            self.need_global(pak.qbkey(name))
        for name, text in self.strings_for_host.items():
            key = pak.qbkey(name)
            self.disc.globals[key] = (STRING, text)
            self.need_global(key)
        table = []
        while len(table) < len(self.scripts):
            key = self.queue[len(table)]
            try:
                table.append(self.script(key))
            except Unsupported as e:
                raise SystemExit(f'{self.disc.name(key)}: {e}')
        done = []
        while len(done) < len(self.global_queue):
            key = self.global_queue[len(done)]
            val = self.disc.globals[key]
            if val[0] == NAME and val[1] in self.disc.globals:
                self.need_global(val[1])
            done.append((key, *self.words(val)))
        return table, done

    def pack(self, table, variables):
        out = bytearray(struct.pack('<4s5I', b'GHQB', len(table), len(self.code), len(self.consts),
                                    len(self.fields), len(variables)))
        for row in table:
            out += struct.pack('<3I', *row)
        for row in self.code:
            out += struct.pack('<2I', *row)
        for row in self.consts:
            out += struct.pack('<3I', *row)
        for row in self.fields:
            out += struct.pack('<4I', *row)
        for row in variables:
            out += struct.pack('<4I', *row)
        out += self.strings
        return bytes(out)


def coverage(expanded):
    """Compile each script of qb.pak on its own and report what is refused."""
    disc = Disc(expanded)
    files = {}
    for ext, name, _keys, data in pak.read_pak(f'{expanded}/pak/qb.pak.ps2'):
        if ext == '.qb':
            for key, kind, _val in qb.Qb(data, disc.names).sections():
                if kind == 'script':
                    files[key] = name.replace('\\', '/')
    refused = {}
    for key in disc.scripts:
        c = Compiler(disc)
        c.follow = False
        try:
            c.script(key)
        except (Unsupported, ValueError, KeyError, IndexError, struct.error) as e:
            refused[key] = f'{type(e).__name__}: {e}'
    groups = [('all', ''), ('cripts/guitar', 'cripts/guitar/'), ('guitar_hud*, guitar_menu*, menu/', None)]
    for label, part in groups:
        keys = [k for k in disc.scripts
                if (part is not None and part in files[k]) or
                (part is None and re.search(r'guitar_hud|guitar_menu|menu/', files[k]))]
        bad = sum(k in refused for k in keys)
        print(f'{label}: {len(keys) - bad} of {len(keys)} compile')
    for key, why in refused.items():
        print(f'  refused {disc.name(key)} ({files[key]}): {why}')


class TestDisc:
    """The hand-written scripts and globals of tools/qb_tests_data.py."""

    def __init__(self):
        self.scripts = {pak.qbkey(n): qb_asm.assemble(s) for n, s in qb_tests_data.SCRIPTS.items()}
        self.globals = {pak.qbkey(n): v for n, v in qb_tests_data.GLOBALS.items()}
        self.names = {pak.qbkey(n): n for n in (*qb_tests_data.SCRIPTS, *qb_tests_data.GLOBALS)}

    def name(self, key):
        names = self.names.get(key)
        return names or next((c for c in CFUNCS if pak.qbkey(c) == key), f'0x{key:08x}')


def marker_globals(expanded, disc):
    """Compile the career songs' `<name>_markers` arrays from their song paks.

    The detailed stats screen reads `$<song_prefix>_markers` (a marker struct's
    `marker` field is the section name string). They live in the song paks, not
    qb.pak, so add them to the compiler's globals and extra list.
    """
    import build_songs as bs
    g = bs.script_globals()
    names = {}
    for key, p in g[pak.qbkey('permanent_songlist_props')].items():
        name = p.get_('name') if isinstance(p, dict) else None
        if isinstance(name, str):
            names[key] = name
    extra = []
    seen_names = set()
    song_names = []
    for list_name in ('GH3_Career_Songs', 'GH3_General_Songs', 'GH3_Bonus_Songs'):
        for tier in g[pak.qbkey(list_name)].values():
            if not isinstance(tier, dict):
                continue
            songs = tier.get(pak.qbkey('songs'))
            if not songs:
                continue
            for song_key in songs:
                name = names.get(int(song_key))
                if name and name not in seen_names:
                    seen_names.add(name)
                    song_names.append(name)
    for name in song_names:
            markers = None
            try:
                for ext, record, _keys, data in pak.read_pak(f'{expanded}/songs/{name}.pak.ps2'):
                    if record.endswith('.mid.qb.ps2'):
                        sg = bs.globals_of(data)
                        markers = sg.get(pak.qbkey(f'{name}_markers'))
                        break
            except OSError:
                markers = None
            if markers is None:
                continue
            arr = []
            for m in markers:
                fields = []
                for fk, fv in m.items():
                    if fk == pak.qbkey('time'):
                        fields.append((fk, (INT, int(fv) & 0xffffffff)))
                    elif fk == pak.qbkey('marker'):
                        if isinstance(fv, bs.Global):
                            text = g.get(int(fv), str(fv))
                        elif isinstance(fv, bs.Ref):
                            text = disc.name(int(fv))
                        elif isinstance(fv, str):
                            text = fv
                        else:
                            text = str(fv)
                        fields.append((fk, (STRING, text.encode('latin1'))))
                    elif isinstance(fv, bs.Global):
                        fields.append((fk, (GLOBALREF, int(fv))))
                    elif isinstance(fv, bs.Ref):
                        fields.append((fk, (NAME, int(fv))))
                    elif isinstance(fv, str):
                        fields.append((fk, (STRING, fv.encode('latin1'))))
                    else:
                        fields.append((fk, (INT, int(fv) & 0xffffffff)))
                arr.append((0, (STRUCT, fields)))
            key = pak.qbkey(f'{name}_markers')
            disc.globals[key] = (ARRAY, arr)
            extra.append(f'{name}_markers')
    return extra


def build(disc, roots, extra, out, strings=None):
    # The port's movie player draws over the whole frame and holds no pak or
    # scene heaps, so the original pre_movie_cleanup/post_movie_reset (which
    # shut down and restart the pak manager and flow state) are no-ops. The
    # career flow manager stays real for the career screens.
    for name in ('pre_movie_cleanup', 'post_movie_reset'):
        key = pak.qbkey(name)
        if key in disc.scripts:
            disc.scripts[key] = b'\x24'
    # create_credits_menu's scrolling_list_move_item waits in the blocking
    # domorph for the whole 14 s scroll; ~24 live items need ~24 threads and
    # the VM has 16. The port's version starts the same morph without blocking
    # and screen.blood removes the item when the morph completes.
    key = pak.qbkey('scrolling_list_move_item')
    if key in disc.scripts:
        disc.scripts[key] = qb_asm.assemble('''
spawnscriptnow scrolling_list_queue_next_item params = { <...> }
spawnscriptnow fade_in_credit_item params = { <...> }
target_pos = ( <item_pos> - ( p(0,1) * <distance> ) )
DoScreenElementMorph id = <item_id> time = <time> pos = <target_pos>
''')
    # The character-select/hub screens call create_guitarist for the 3D
    # preview. The port has no composite scene objects; keep the screens'
    # state updates (do_character_hub_dirty writes player1_status) and make
    # the preview creation a success no-op.
    key = pak.qbkey('create_guitarist')
    if key in disc.scripts:
        disc.scripts[key] = qb_asm.assemble('return { true }')
    # The character hub's 3D preview setup/teardown starts the guitarist
    # composite monitor and 3D cameras; the port's 2D screens only need its
    # creation flag, so setup marks the hub current and teardown stays safe.
    key = pak.qbkey('setup_character_hub')
    if key in disc.scripts:
        disc.scripts[key] = qb_asm.assemble('change { g_hub_created = 1 }')
    # In career flows, Blood owns the gameplay scene; kill_gem_scroller runs
    # only as result-screen cleanup in the script VM and has nothing to tear
    # down there (the 3D gem scroller is not created in the menu VM).
    key = pak.qbkey('kill_gem_scroller')
    if key in disc.scripts:
        disc.scripts[key] = b'\x24'
    # The memory-card sequence is not ported and no fake card UI is shown.
    # Keep the disc's own no-autosave shell branch for every autosave state:
    # it schedules waitandfinishautosave, which reports save success next
    # frame while the host keeps persistence through the main VM's tags.
    key = pak.qbkey('memcard_sequence_begin_autosave')
    if key in disc.scripts:
        disc.scripts[key] = qb_asm.assemble('SpawnScriptLater { waitandfinishautosave }')
    # get_song_end_time reads the `<song>_song_expert` chart arrays, which
    # the 2D menu VMs do not hold (the original loads them when a song starts).
    # The port seeds the song length from charts.bin in $practice_end_time, so
    # the fail/song-ended completion percent uses the real length; without it
    # keep the old fallback 2.
    key = pak.qbkey('get_song_end_time')
    if key in disc.scripts:
        disc.scripts[key] = qb_asm.assemble('''
if ( $practice_end_time > 0 )
 return total_end_time = ( $practice_end_time )
endif
return total_end_time = 2
''')
    # The fail-song sound cleanup calls the background crowd crossfade system
    # (stream loops and scripts that are not ported for the 2D menu VM). The
    # hosts own song audio; keep the cleanup call as a no-op in this VM.
    key = pak.qbkey('GH3_SFX_fail_song_stop_sounds')
    if key in disc.scripts:
        disc.scripts[key] = b'\x24'
    # Actions that enter gameplay or restart a song: the flow manager still
    # performs the state transition and its destroy/create scripts, but the
    # port's Blood game owns song start/restart. The bridge sees the flow state
    # change (play_song_fs) and maps it to CF_START_SONG/CF_RETRY_SONG.
    for key in ('start_song', 'start_encore', 'restart_song', 'career_restart_song'):
        k = pak.qbkey(key)
        if k in disc.scripts:
            disc.scripts[k] = b'\x24'
    c = Compiler(disc)
    c.strings_for_host = strings or {}
    table, variables = c.compile(roots, extra)
    blob = c.pack(table, variables)
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    with open(out, 'wb') as f:
        f.write(blob)
    source = sum(len(c.disc.scripts[row[0]]) for row in table)
    print(f'{out}: {len(blob)} bytes; {len(table)} scripts ({source} bytes of QB) -> {len(c.code)} instructions, '
          f'{len(c.consts)} constants, {len(c.fields)} struct fields, {len(variables)} globals')
    return c, table


def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--coverage':
        coverage(sys.argv[2] if len(sys.argv) > 2 else 'expanded')
        return
    expanded = sys.argv[1] if len(sys.argv) > 1 else 'expanded'
    out = sys.argv[2] if len(sys.argv) > 2 else 'port/assets/qb.bin'
    disc = Disc(expanded)
    extra = list(EXTRA_GLOBALS) + marker_globals(expanded, disc)
    c, table = build(disc, ROOTS, extra, out, HOST_STRINGS)
    for row in table:
        print('  script', c.disc.name(row[0]))
    print('  not implemented (error if reached):', ', '.join(sorted(c.unsupported)) or 'none')
    test = TestDisc()
    build(test, list(qb_tests_data.SCRIPTS), list(qb_tests_data.GLOBALS),
          os.path.join(os.path.dirname(out), 'qb_test.bin'))


if __name__ == '__main__':
    main()
