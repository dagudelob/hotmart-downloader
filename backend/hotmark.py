# # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # #
#                                      Hotmart Course Downloader                                                      #
#                                                                                                                     #
#  Based on the original gist by @juvenal: https://gist.github.com/juvenal/2d9a822325769d30c45c635fbf388c1b           #
#  With support for downloading Google Drive embedded files and external video hosts (Vimeo/YouTube)                  #
# # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # # #

# Requirements:
# - FFMPEG installed in the system and added to PATH
# - Python libraries: pip install -r requirements.txt (m3u8, beautifulsoup4, requests)

import time
import requests
import m3u8  # pip install m3u8
import re
import os
import json
from dotenv import load_dotenv

load_dotenv()
from urllib.parse import urljoin, urlparse, parse_qs
from bs4 import BeautifulSoup  # pip install beautifulsoup4
import subprocess
import glob
import threading
import errno
import shutil
from concurrent.futures import ThreadPoolExecutor

# Import modular helper functions
from utils import slugify, lesson_video_filename
from logger import loga, debug, http_log, set_debug_log, print_color
from cli import select_item_cli, input_number_cli
from auth import autenticacao, update_env_download_dir
from gdrive import extrair_google_drive_urls, baixar_google_drive


class InsufficientDiskSpaceError(OSError):
    """Raised when disk storage is full or below the required threshold for downloading videos."""


def is_no_space_error(err) -> bool:
    if isinstance(err, InsufficientDiskSpaceError):
        return True
    if isinstance(err, OSError) and getattr(err, "errno", None) == errno.ENOSPC:
        return True
    text = str(err).lower()
    return "no space left on device" in text or "sin espacio" in text or "[errno 28]" in text


def check_disk_space(path: str, min_free_mb: int = 200) -> float:
    """
    Checks available free disk space for `path`.
    Returns free space in MB, or raises InsufficientDiskSpaceError if below `min_free_mb`.
    """
    target = os.path.abspath(path or ".")
    probe = target
    while not os.path.exists(probe):
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    usage = shutil.disk_usage(probe)
    free_mb = usage.free / (1024 * 1024)
    if free_mb < min_free_mb:
        raise InsufficientDiskSpaceError(
            f"Sin espacio suficiente en disco en '{target}' ({free_mb:.1f} MB libres; se requieren al menos {min_free_mb} MB). "
            f"Libera espacio o cambia la carpeta de descargas."
        )
    return free_mb


def fetch_course_navigation(authMart, dominio, nav_headers):
    """
    Retrieve modules and pages of the course from Hotmart API.
    Supports gateway fallback routing.
    Raises RuntimeError on failure instead of calling exit() so web server stays alive.
    """
    # Pre-load x-product-id from .env or config_cursos.py if available (avoids extra API round-trips)
    if 'x-product-id' not in nav_headers:
        env_pid = (os.getenv("PRODUCT_ID") or os.getenv("PRODUCTID") or "").strip()
        if env_pid:
            nav_headers['x-product-id'] = env_pid
        else:
            try:
                from config_cursos import CURSOS_SUBDOMINIOS
                for item in CURSOS_SUBDOMINIOS:
                    if item.get("subdomain") == dominio and item.get("productId"):
                        nav_headers['x-product-id'] = str(item["productId"])
                        break
            except Exception:
                pass

    # First attempt: new consumption gateway with subdomain (current active architecture)
    resp_nav = None
    try:
        resp_nav = authMart.get(
            f'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v1/navigation?subdomain={dominio}',
            headers=nav_headers,
            timeout=15
        )
        if resp_nav.status_code == 200 and 'modules' in resp_nav.json():
            return resp_nav.json()
    except Exception:
        pass

    # Secondary attempt: new club API host
    if not resp_nav or resp_nav.status_code != 200:
        try:
            resp_nav = authMart.get(
                f'https://api-club-hot-club-api.cb.hotmart.com/rest/v3/navigation?subdomain={dominio}',
                headers=nav_headers,
                timeout=15
            )
            if resp_nav.status_code == 200 and 'modules' in resp_nav.json():
                return resp_nav.json()
        except Exception:
            pass

    # Fallback: fetch productId dynamically if still getting 400 x-product-id error
    if resp_nav and resp_nav.status_code == 400 and 'x-product-id' in resp_nav.text:
        status_urls = [
            'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v1/memberships',
            f'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v1/user/{dominio}/status',
            f'https://api-club-hot-club-api.cb.hotmart.com/rest/v3/membership?subdomain={dominio}',
            'https://api-club-hot-club-api.cb.hotmart.com/rest/v3/membership',
        ]
        for status_url in status_urls:
            try:
                resp_mem = authMart.get(status_url, headers=nav_headers, timeout=10)
                if resp_mem.status_code == 200:
                    data = resp_mem.json()
                    p_id = None
                    if isinstance(data, list):
                        items = data
                    elif isinstance(data, dict):
                        items = data.get('items') or [data]
                    else:
                        items = []

                    for it in items:
                        resource = it.get('resource', it) if isinstance(it, dict) else {}
                        sub = resource.get('subdomain') or it.get('subdomain')
                        if sub == dominio or not sub:
                            p_id = resource.get('productId') or resource.get('id') or it.get('productId') or it.get('id')
                            if p_id:
                                break

                    if p_id:
                        nav_headers['x-product-id'] = str(p_id)
                        resp_nav = authMart.get(
                            f'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v1/navigation?subdomain={dominio}',
                            headers=nav_headers
                        )
                        if resp_nav.status_code == 200:
                            break
            except Exception:
                continue

    if resp_nav.status_code == 200:
        curso = resp_nav.json()
        if 'modules' not in curso and 'data' in curso:
            curso['modules'] = curso['data']
        return curso
    else:
        print_color(f"[ERROR] Could not retrieve modules list (HTTP {resp_nav.status_code}):")
        print_color(f"[ERROR] API Response: {resp_nav.text[:300]}")
        raise RuntimeError(f"Hotmart API returned {resp_nav.status_code}: {resp_nav.text[:200]}")


def _dedupe_lesson_videos(videos):
    """Drop repeated media entries so the same video is not saved twice."""
    seen = set()
    unique = []
    for item in videos or []:
        if not item or len(item) < 2:
            continue
        key = str(item[1] or (item[2] if len(item) > 2 else "") or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def _video_file_ready(path):
    return os.path.isfile(path) and os.path.getsize(path) > 0


def _part_progress(outer_progress, index, total, step, total_steps, percentage, status_msg):
    if not outer_progress:
        return
    if total > 1:
        percentage = int(((index - 1) * 100 + percentage) / total)
        status_msg = f"Part {index}/{total}: {status_msg}"
    try:
        outer_progress(step, total_steps, percentage, status_msg)
    except Exception:
        pass


def download_class_video(aula, modulo, folder_path_class, first_folder, authMart, nav_headers, dominio, progress_callback=None):
    """
    Downloads native HLS videos or external streams (Vimeo, YouTube) for a given class.

    Lessons that contain more than one video are saved as separate files
    using the same `{order}.{slug}.mp4` pattern as the rest of the course.
    Each part is skipped only when that exact file is already present.
    """
    outer_progress = progress_callback
    allocated_names = set()

    def allocate_video_filename(media_name, index, total):
        filename = lesson_video_filename(aula[0], aula[1], index, total, media_name)
        if filename in allocated_names:
            stem = filename[:-4] if filename.lower().endswith(".mp4") else filename
            filename = f"{stem}-{index}.mp4"
        allocated_names.add(filename)
        return filename

    # Case A: External video provider (Vimeo / YouTube)
    if not aula[3]['videos']:
        loga(first_folder, "WARN", "Class does not contain native Hotmart videos, checking external hosts...")
        desct = aula[5].get('html_content', '')
        if not desct:
            return

        try:
            pjson = BeautifulSoup(desct, features="html.parser")
            viframe = pjson.find_all("iframe")
            external_links = []
            for i in viframe:
                raw_src = i.get("src", "")
                src = str(raw_src) if raw_src else ""
                if not src:
                    continue

                linkV = ""
                if 'player.vimeo' in src:
                    loga(first_folder, "INFO", f"[INFO] Vimeo video detected: {src}")
                    linkV = src.split('?')[0] if '?' in src else src
                    if linkV.endswith("/"):
                        linkV = linkV.rstrip("/").split("/")[-1]

                elif 'vimeo.com' in src:
                    loga(first_folder, "INFO", f"[INFO] Vimeo video detected: {src}")
                    parts = src.split('vimeo.com/')
                    vimeoID = parts[1] if len(parts) > 1 else ""
                    if "?" in vimeoID:
                        vimeoID = vimeoID.split("?")[0]
                    linkV = "https://player.vimeo.com/video/" + vimeoID

                elif "wistia.com" in src:
                    loga(first_folder, "ERROR", f"[ERROR] WISTIA video detected: {src} - wistia download is not supported")
                    continue

                elif "youtube.com" in src or "youtu.be" in src:
                    loga(first_folder, "INFO", f"[INFO] YouTube video detected: {src}")
                    linkV = src
                else:
                    continue

                if linkV and linkV not in external_links:
                    external_links.append(linkV)

            total_videos = len(external_links)
            for idx_vid, linkV in enumerate(external_links, start=1):
                video_filename = allocate_video_filename("", idx_vid, total_videos)
                folder_path_class_video = os.path.join(folder_path_class, video_filename)
                if _video_file_ready(folder_path_class_video):
                    print_color(f"[INFO] Video downloaded already: {video_filename}, skipping...")
                    loga(first_folder, "INFO", f"Video downloaded already: {video_filename}, skipped")
                    _part_progress(outer_progress, idx_vid, total_videos, 100, 100, 100, "video downloaded already")
                    continue

                print_color(f"[DOWNLOAD] Downloading external class: {video_filename}")
                yt_cmd = [
                    "yt-dlp",
                    "--referer", f"https://{dominio}.club.hotmart.com/",
                    "-f", "best",
                    "-o", os.path.abspath(folder_path_class_video),
                    linkV
                ]
                subprocess.run(yt_cmd, capture_output=True)
                loga(first_folder, "INFO", f"External video saved: {video_filename}")
                _part_progress(outer_progress, idx_vid, total_videos, 100, 100, 100, "Successfully downloaded")
        except Exception as e_ext:
            loga(first_folder, "WARN", f"Failed parsing external videos: {e_ext}")
            if outer_progress:
                try:
                    outer_progress(0, 100, 0, f"Error: {str(e_ext)}")
                except Exception:
                    pass
        return

    # Case B: Native Hotmart HLS player
    videos = _dedupe_lesson_videos(aula[3]['videos'])
    total_videos = len(videos)
    if total_videos > 1:
        legacy_name = allocate_video_filename("", 1, 1)
        allocated_names.clear()
        legacy_path = os.path.join(folder_path_class, legacy_name)
        if _video_file_ready(legacy_path):
            warn = (
                f"Lesson '{aula[1]}' has {total_videos} videos. "
                f"'{legacy_name}' was saved by the single-file downloader and may contain only one part. "
                f"Leaving it in place. Each part is saved as its own file."
            )
            print_color(f"[WARN] {warn}")
            loga(first_folder, "WARN", warn)

    for idx_vid, video_item in enumerate(videos, start=1):
        videoHash = video_item[1]
        mediaUrl = video_item[2] if len(video_item) > 2 else ""
        media_name = video_item[0] if video_item else ""
        video_filename = allocate_video_filename(media_name, idx_vid, total_videos)
        folder_path_class_video = os.path.join(folder_path_class, video_filename)

        def progress_callback(step, total, percentage, status_msg="Downloading...", _idx=idx_vid, _total=total_videos):
            _part_progress(outer_progress, _idx, _total, step, total, percentage, status_msg)

        if _video_file_ready(folder_path_class_video):
            print_color(f"[INFO] Video downloaded already: {video_filename}, skipping...")
            loga(first_folder, "INFO", f"Video downloaded already: {video_filename}, skipped")
            progress_callback(100, 100, 100, "video downloaded already")
            continue

        part_label = f" part {idx_vid}/{total_videos}" if total_videos > 1 else ""
        print_color(f"[DOWNLOAD] Attempting to download Hotmart class{part_label}: {video_filename}")
        loga(first_folder, "INFO", f"Attempting to download class {str(aula[0])} ({aula[1]}){part_label} -> {video_filename}")

        debug(f"=== Starting download video hash={videoHash} ===")
        debug(f"mediaUrl: {mediaUrl}")

        # Determine if it's a native Hotmart player embed
        is_native_hotmart = mediaUrl and any(d in mediaUrl for d in ['cf-embed.play.hotmart.com', 'play.hotmart.com', 'hotmart.com/embed'])

        # Strategy 1: yt-dlp (Only for external domains, skip for native Hotmart player)
        if mediaUrl and not is_native_hotmart:
            print_color(f"[YTDLP] Attempting with Chrome cookies: {mediaUrl[:70]}...")
            yt_cmd = [
                "yt-dlp",
                "--cookies-from-browser", "chrome",
                "--referer", f"https://{dominio}.club.hotmart.com/",
                "--add-header", "Origin:https://cf-embed.play.hotmart.com",
                "--user-agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "--no-warnings",
                "-o", os.path.abspath(folder_path_class_video),
                mediaUrl
            ]
            try:
                res_yt = subprocess.run(yt_cmd, capture_output=True, text=True)
                if os.path.exists(folder_path_class_video) and os.path.getsize(folder_path_class_video) > 0:
                    size_mb = os.path.getsize(folder_path_class_video) / (1024 * 1024)
                    print_color(f"[SUCCESS] Video downloaded successfully via yt-dlp ({size_mb:.2f} MB)")
                    loga(first_folder, "INFO", f"Video downloaded successfully via yt-dlp ({size_mb:.2f} MB): {video_filename}")
                    if progress_callback:
                        try:
                            progress_callback(100, 100, 100, "Successfully downloaded")
                        except Exception:
                            pass
                    continue
            except Exception as e_yt:
                debug(f"[YTDLP] {e_yt}")

        hls_url = None

        # Strategy 2: Direct Embed Page HTML Extraction (Primary for Native Hotmart)
        if mediaUrl:
            print_color(f"[HTTP] Requesting embed page: {mediaUrl[:75]}...")
            ticket_resp = authMart.get(mediaUrl, headers=nav_headers)
            if ticket_resp.status_code == 200:
                try:
                    ticket_data = ticket_resp.json()
                    if isinstance(ticket_data, dict):
                        assets = ticket_data.get('assets', [])
                        for asset in assets:
                            if asset.get('url') and 'm3u8' in asset.get('url'):
                                hls_url = asset.get('url')
                                break
                        if not hls_url:
                            hls_url = ticket_data.get('mediaSrcUrl') or ticket_data.get('url') or ticket_data.get('hlsUrl')
                except Exception:
                    pass

                if not hls_url and ticket_resp.text:
                    raw_text = ticket_resp.text
                    try:
                        raw_text = raw_text.encode('utf-8').decode('unicode_escape', errors='replace')
                    except Exception:
                        pass
                    raw_text = raw_text.replace('\\/', '/').replace('\\u0026', '&').replace('\\u003d', '=').replace('\\u003D', '=')
                    m3u8_matches = re.findall(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', raw_text)
                    if m3u8_matches:
                        for m in m3u8_matches:
                            if 'hdnts=' in m or 'Key-Pair-Id=' in m or 'token=' in m or 'Signature=' in m:
                                hls_url = m
                                break
                        if not hls_url:
                            for m in m3u8_matches:
                                if 'master' in m or 'play' in m:
                                    hls_url = m
                                    break
                        if not hls_url:
                            hls_url = m3u8_matches[0]
                    if hls_url:
                        from urllib.parse import unquote
                        hls_url = unquote(hls_url)

        # Strategy 3: API Player Fallback (if embed page didn't yield m3u8)
        if not hls_url:
            jwt_in_url = None
            if mediaUrl and 'jwtToken=' in mediaUrl:
                try:
                    qs_m = parse_qs(urlparse(mediaUrl).query)
                    if 'jwtToken' in qs_m:
                        jwt_in_url = qs_m['jwtToken'][0]
                except Exception:
                    pass

            for api_path in ["v2", "v1"]:
                player_api_url = f"https://api-player.hotmart.com/{api_path}/media/{videoHash}/assets"
                player_api_headers = {
                    'origin': 'https://cf-embed.play.hotmart.com',
                    'referer': mediaUrl or 'https://cf-embed.play.hotmart.com/',
                    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
                }
                if jwt_in_url:
                    player_api_headers['authorization'] = f'Bearer {jwt_in_url}'
                elif 'authorization' in authMart.headers:
                    player_api_headers['authorization'] = authMart.headers['authorization']

                try:
                    resp_p = authMart.get(player_api_url, headers=player_api_headers)
                    if resp_p.status_code == 200:
                        p_data = resp_p.json()
                        assets = p_data.get('assets', [])
                        for a_item in assets:
                            if a_item.get('url') and 'm3u8' in a_item.get('url'):
                                hls_url = a_item.get('url')
                                break
                        if not hls_url:
                            hls_url = p_data.get('mediaSrcUrl') or p_data.get('url') or p_data.get('hlsUrl')
                        if hls_url:
                            break
                except Exception as e_papi:
                    debug(f"[API PLAYER] {e_papi}")

        # Strategy 4: Fallback ticket endpoints
        if not hls_url:
            ticket_endpoints = [
                f"https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v1/lessons/{aula[2]}/medias/{videoHash}/ticket",
                f"https://api-player.hotmart.com/v1/media/{videoHash}/ticket",
                f"https://api-club-hot-club-api.cb.hotmart.com/rest/v3/media/{videoHash}/ticket"
            ]
            for ep in ticket_endpoints:
                try:
                    print_color(f"[HTTP] Querying ticket endpoint: {ep[:70]}...")
                    t_resp = authMart.get(ep, headers=nav_headers, timeout=10)
                    if t_resp.status_code == 200:
                        try:
                            t_json = t_resp.json()
                            hls_url = t_json.get('mediaSrcUrl') or t_json.get('url') or t_json.get('hlsUrl')
                            if hls_url:
                                break
                        except Exception:
                            pass
                except Exception:
                    continue

        if not hls_url:
            print_color(f"[ERROR] Could not obtain HLS URL for {videoHash}. Please review debug.log inside the course folder.")
            loga(first_folder, "ERROR", f"No se obtuvo hls_url para videoHash={videoHash}")
            continue

        # Load master playlist and fetch highest quality segment URI
        player_headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Origin': 'https://cf-embed.play.hotmart.com',
            'Referer': mediaUrl if mediaUrl else 'https://cf-embed.play.hotmart.com/'
        }

        print_color(f"[HTTP] Requesting master playlist from: {hls_url[:80]}...")
        teste = authMart.get(hls_url, headers=player_headers)
        if teste.status_code != 200:
            player_headers['Referer'] = f"https://{dominio}.club.hotmart.com/"
            teste = authMart.get(hls_url, headers=player_headers)

        if teste.status_code != 200:
            print_color(f"[ERROR] HTTP {teste.status_code} retrieving master playlist")
            continue

        masterPlaylist = m3u8.loads(teste.text)
        if masterPlaylist.playlists:
            masterPlaylist.playlists.sort(key=lambda p: p.stream_info.bandwidth if p.stream_info.bandwidth else 0, reverse=True)
            variant_url = urljoin(hls_url, masterPlaylist.playlists[0].uri)
            base_q = urlparse(hls_url).query
            if base_q and not urlparse(variant_url).query:
                variant_url = f"{variant_url}?{base_q}"
        else:
            variant_url = hls_url

        print_color(f"[HTTP] Downloading variant manifest from: {variant_url[:80]}...")
        highqual = authMart.get(variant_url, headers=player_headers)
        if highqual.status_code != 200:
            print_color(f"[ERROR] HTTP {highqual.status_code} obtaining variant quality playlist")
            continue

        targetm3u8 = m3u8.loads(highqual.text)
        total_segmentos = len(targetm3u8.segments)
        print_color(f"[INFO] Total video segments to download: {total_segmentos}")

        # Rewrite dump.m3u8 locally
        clean_lines = []
        for line in highqual.text.splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith('#'):
                clean_lines.append(os.path.basename(urlparse(stripped).path))
            elif stripped.startswith('#EXT-X-KEY') or stripped.startswith('#EXT-X-SESSION-KEY'):
                key_match = re.search(r'URI="([^"]+)"', stripped)
                if key_match:
                    key_local_name = os.path.basename(urlparse(key_match.group(1)).path)
                    line = re.sub(r'URI="[^"]+"', f'URI="{key_local_name}"', line)
                clean_lines.append(line)
            else:
                clean_lines.append(line)

        safe_hash = re.sub(r'[^A-Za-z0-9._-]', '_', str(videoHash or idx_vid))[:80] or "video"
        temp_abs = os.path.abspath(os.path.join('temp', safe_hash))
        os.makedirs(temp_abs, exist_ok=True)
        # Verify sufficient disk space on both destination and temp directories before downloading
        check_disk_space(folder_path_class, min_free_mb=200)
        check_disk_space(temp_abs, min_free_mb=200)
        with open(os.path.join(temp_abs, 'dump.m3u8'), 'w', encoding='utf-8') as dump:
            dump.write("\n".join(clean_lines))

        # Parallel download of segments
        key_uri = None
        for segment in targetm3u8.segments:
            if segment.key and segment.key.uri:
                key_uri = segment.key.uri
                break

        completed_count = 0
        count_lock = threading.Lock()

        def download_single_segment(seg_tuple):
            nonlocal completed_count
            idx_seg, seg_item = seg_tuple
            seg_rel_uri = seg_item.uri
            seg_url = seg_rel_uri if seg_rel_uri.startswith("http") else urljoin(variant_url, seg_rel_uri)
            var_q = urlparse(variant_url).query
            if var_q and not urlparse(seg_url).query:
                seg_url = f"{seg_url}?{var_q}"

            local_seg_filename = os.path.basename(urlparse(seg_rel_uri).path)
            local_seg_path = os.path.join(temp_abs, local_seg_filename)

            # Retry up to 3 times on transient network error
            for attempt in range(3):
                try:
                    frag = authMart.get(seg_url, headers=player_headers, timeout=30)
                    if frag.status_code == 200:
                        with open(local_seg_path, 'wb') as sfrag:
                            sfrag.write(frag.content)
                        break
                except OSError as os_err:
                    if is_no_space_error(os_err):
                        raise InsufficientDiskSpaceError(
                            f"Sin espacio en disco al descargar segmentos del video en '{temp_abs}'. Libera espacio o cambia la carpeta de descargas."
                        ) from os_err
                    if attempt < 2:
                        time.sleep(1)
                except Exception:
                    if attempt < 2:
                        time.sleep(1)

            with count_lock:
                completed_count += 1
                current_done = completed_count
                porcentaje = int((current_done / total_segmentos) * 100)
                try:
                    print(f"\r[DESCARGA VIDEO] [{porcentaje:3d}%] Segment {current_done}/{total_segmentos}", end="", flush=True)
                except Exception:
                    pass
                if progress_callback:
                    try:
                        progress_callback(current_done, total_segmentos, porcentaje, f"Segment {current_done}/{total_segmentos}")
                    except Exception:
                        pass

        # Execute downloads with 8 workers in parallel
        with ThreadPoolExecutor(max_workers=8) as executor:
            list(executor.map(download_single_segment, enumerate(targetm3u8.segments, 1)))

        try:
            print()  # Finalize carriage return
        except Exception:
            pass

        loga(first_folder, "INFO", f"All {total_segmentos} HLS segments downloaded successfully")

        # Download decryption key if exists
        if key_uri:
            print_color(f"[HTTP] Downloading decryption key: {key_uri[:60]}...")
            if progress_callback:
                try:
                    progress_callback(total_segmentos, total_segmentos, 95, "Downloading key...")
                except Exception:
                    pass
            key_url = key_uri if key_uri.startswith("http") else urljoin(variant_url, key_uri)
            var_q = urlparse(variant_url).query
            if var_q and not urlparse(key_url).query:
                key_url = f"{key_url}?{var_q}"
            
            local_key_filename = os.path.basename(urlparse(key_uri).path)
            fragkey = authMart.get(key_url, headers=player_headers)
            with open(os.path.join(temp_abs, local_key_filename), 'wb') as skey:
                skey.write(fragkey.content)
            print_color("[INFO] Decryption key downloaded successfully")

        # FFMPEG assembly without os.chdir and without shell=True
        print_color("[FFMPEG] Assembling .mp4 video...")
        if progress_callback:
            try:
                progress_callback(total_segmentos, total_segmentos, 98, "Assembling with FFMPEG...")
            except Exception:
                pass
        dest_abs = os.path.abspath(folder_path_class_video)
        
        ffmpeg_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning",
            "-allowed_extensions", "ALL",
            "-protocol_whitelist", "file,http,https,tcp,tls,crypto",
            "-i", "dump.m3u8",
            "-c", "copy",
            dest_abs
        ]

        loga(first_folder, "INFO", "Executing FFMPEG")
        try:
            proc = subprocess.run(ffmpeg_cmd, cwd=temp_abs, capture_output=True, text=True, stdin=subprocess.DEVNULL)
            if proc.returncode == 0 and os.path.exists(dest_abs) and os.path.getsize(dest_abs) > 0:
                size_mb = os.path.getsize(dest_abs) / (1024 * 1024)
                print_color(f"[SUCCESS] Video downloaded and saved to: {dest_abs} ({size_mb:.2f} MB)")
                loga(first_folder, "INFO", f"Video saved ({size_mb:.2f} MB)")
                if progress_callback:
                    try:
                        progress_callback(total_segmentos, total_segmentos, 100, "Successfully downloaded")
                    except Exception:
                        pass
            else:
                # Remove empty/corrupt output file if created
                if os.path.exists(dest_abs) and os.path.getsize(dest_abs) == 0:
                    try:
                        os.remove(dest_abs)
                    except Exception:
                        pass

                stderr_text = (proc.stderr or "").strip()
                print_color(f"[ERROR] FFMPEG failed: {stderr_text}")
                loga(first_folder, "ERROR", f"FFMPEG failed: {stderr_text}")

                if is_no_space_error(stderr_text):
                    err_msg = (
                        f"Sin espacio en disco al guardar el video '{os.path.basename(dest_abs)}'. "
                        f"Libera espacio o cambia la carpeta de descargas."
                    )
                    if progress_callback:
                        try:
                            progress_callback(0, total_segmentos, 0, f"Error: {err_msg}")
                        except Exception:
                            pass
                    raise InsufficientDiskSpaceError(err_msg)

                err_msg = f"FFMPEG falló al ensamblar '{os.path.basename(dest_abs)}'"
                if progress_callback:
                    try:
                        progress_callback(0, total_segmentos, 0, f"Error: {err_msg}")
                    except Exception:
                        pass
                raise RuntimeError(f"{err_msg}: {stderr_text[-300:]}")
        finally:
            time.sleep(0.5)
            for f in glob.glob(os.path.join(temp_abs, "*")):
                if os.path.isfile(f):
                    try:
                        os.remove(f)
                    except Exception:
                        pass
            try:
                os.rmdir(temp_abs)
            except Exception:
                pass

            loga(first_folder, "INFO", "Temporary folder cleared")


def fetch_page_complementary_content(authMart, nav_headers, page_hash):
    """Lesson files are listed on the materials tab, not in the lesson JSON."""
    urls = [
        f'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v1/pages/{page_hash}/complementary-content',
        f'https://hotmart.com/api/club/consumption/v1/pages/{page_hash}/complementary-content',
    ]
    for url in urls:
        try:
            resp = authMart.get(url, headers=nav_headers, timeout=20)
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, dict):
                    return data
        except Exception:
            continue
    return {}


def _attachment_api_headers(nav_headers):
    """
    api-club-hot-club-api returns 403 Forbidden access when the club header is
    present. The session sends that header for the consumption API, so this
    one request has to drop it.
    """
    headers = dict(nav_headers or {})
    headers['club'] = None
    return headers


def _safe_attachment_name(raw_name, file_order, used_names):
    cleaned = os.path.basename((raw_name or '').replace('\\', '/')).strip()
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '', cleaned).strip().rstrip('.')
    if not cleaned or cleaned in {'.', '..'}:
        cleaned = f"attachment-{file_order or 1}"
    if cleaned not in used_names:
        used_names.add(cleaned)
        return cleaned
    stem, ext = os.path.splitext(cleaned)
    suffix = file_order or 1
    candidate = f"{stem}-{suffix}{ext}"
    extra = 2
    while candidate in used_names:
        candidate = f"{stem}-{suffix}-{extra}{ext}"
        extra += 1
    used_names.add(candidate)
    return candidate


def _stream_response_to_file(response, dest_path):
    tmp_path = dest_path + ".part"
    try:
        with open(tmp_path, 'wb') as handle:
            for chunk in response.iter_content(chunk_size=256 * 1024):
                if chunk:
                    handle.write(chunk)
        os.replace(tmp_path, dest_path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _save_attachment_payload(info, dest_path):
    if isinstance(info, dict) and 'directDownloadUrl' in info:
        with requests.get(info['directDownloadUrl'], stream=True, timeout=300) as payload:
            if payload.status_code != 200:
                raise Exception(f"HTTP Error {payload.status_code}")
            _stream_response_to_file(payload, dest_path)
        return
    if isinstance(info, dict) and 'lambdaUrl' in info:
        lambda_response = requests.get(
            info['lambdaUrl'],
            headers={'token': info.get('token', '')},
            timeout=60,
        )
        if lambda_response.status_code != 200:
            raise Exception(f"HTTP Error {lambda_response.status_code}")
        file_url = (lambda_response.text or '').strip().strip('"')
        if not file_url.startswith('http'):
            raise Exception("Missing download URL in API response")
        with requests.get(file_url, stream=True, timeout=300) as payload:
            if payload.status_code != 200:
                raise Exception(f"HTTP Error {payload.status_code}")
            _stream_response_to_file(payload, dest_path)
        return
    raise Exception("Missing download URL in API response")


def _remember_attachments(aula, lesson_json, complementary):
    raw = []
    for source in (lesson_json, complementary):
        if isinstance(source, dict):
            raw.extend(source.get('attachments') or [])
    existing_ids = {item[0] for item in aula[4]['anexos'] if item and item[0]}
    used_names = {item[1] for item in aula[4]['anexos'] if len(item) > 1 and item[1]}
    for anexo in raw:
        if not isinstance(anexo, dict):
            continue
        anexo_id = anexo.get('fileMembershipId') or anexo.get('id')
        if not anexo_id or anexo_id in existing_ids:
            continue
        existing_ids.add(anexo_id)
        name = _safe_attachment_name(
            anexo.get('fileName') or anexo.get('name'),
            anexo.get('fileOrder'),
            used_names,
        )
        aula[4]['anexos'].append([anexo_id, name, anexo.get('fileSize')])


def _remember_readings(aula, lesson_json, complementary):
    aula[5].setdefault('links', [])
    raw = []
    for source in (lesson_json, complementary):
        if not isinstance(source, dict):
            continue
        raw.extend(source.get('complementaryReadings') or [])
        raw.extend(source.get('links') or [])
    seen = {item[1] for item in aula[5]['links'] if len(item) > 1 and item[1]}
    for link in raw:
        if not isinstance(link, dict):
            continue
        url = link.get('articleUrl') or link.get('url')
        if not url or url in seen:
            continue
        seen.add(url)
        name = re.sub(r'[<>:"/\\|?*]', '', link.get('articleName') or link.get('name') or 'link').strip()
        aula[5]['links'].append([name or 'link', url])


def _attachment_size(item):
    if len(item) < 3 or item[2] in (None, ''):
        return None
    try:
        return int(item[2])
    except (TypeError, ValueError):
        return None


def download_class_assets(aula, modulo, folder_path_class, first_folder, authMart, nav_headers, dominio, progress_callback=None):
    """
    Downloads description, video, lesson files, embedded files, and links for a class.
    """
    # 1. Fetch class details (HTML content description, attachments, readings)
    lesson_json = {}
    desct = ""
    complementary = {}
    try:
        resp_page = None
        # Try consumption gateway first
        try:
            resp_page = authMart.get(
                f'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v2/web/lessons/{aula[2]}',
                headers=nav_headers,
                timeout=10
            )
            if resp_page.status_code == 200:
                lesson_json = resp_page.json()
                desct = lesson_json.get('content') or lesson_json.get('description') or ''
        except Exception:
            pass

        # Secondary fallback: hot-club-api
        if not desct:
            for page_url in [
                f'https://api-club-hot-club-api.cb.hotmart.com/rest/v3/page/{aula[2]}',
                f'https://api-club-hot-club-api.cb.hotmart.com/rest/v4/page/{aula[2]}'
            ]:
                try:
                    r_p = authMart.get(page_url, headers=nav_headers, timeout=10)
                    if r_p.status_code == 200:
                        lesson_json = r_p.json()
                        desct = lesson_json.get('content') or lesson_json.get('description') or ''
                        if desct:
                            break
                except Exception:
                    continue
        
        # Save HTML description
        if desct:
            aula[5]['html_content'] = desct
            with open(f"{folder_path_class}/description.html", 'w', encoding='utf-8') as dd:
                dd.write(str(desct))
                loga(first_folder, "INFO", f"Description saved successfully for class: {str(aula[0])}.{aula[1]}")
    except Exception as e_desc:
        if is_no_space_error(e_desc):
            raise InsufficientDiskSpaceError(
                f"Sin espacio en disco al guardar la descripción de '{str(aula[0])}. {aula[1]}'. "
                f"Libera espacio o cambia la carpeta de descargas."
            ) from e_desc
        loga(first_folder, "WARNING", f"Could not fetch class description for {str(aula[0])}. {aula[1]}: {e_desc}")

    complementary = fetch_page_complementary_content(authMart, nav_headers, aula[2])

    # 2. Process Video downloads
    if not aula[3]['videos']:
        try:
            resp_lesson = authMart.get(
                f'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v2/web/lessons/{aula[2]}',
                headers=nav_headers
            )
            if resp_lesson.status_code == 200:
                lesson_data = resp_lesson.json()
                medias = lesson_data.get('medias') or lesson_data.get('mediasSrc') or []
                for video in medias:
                    v_name = video.get('name') or video.get('mediaName') or 'video'
                    v_code = video.get('code') or video.get('mediaCode') or video.get('id')
                    v_url = video.get('url') or video.get('mediaSrcUrl') or video.get('src')
                    if v_code or v_url:
                        aula[3]['videos'].append([re.sub(r'[<>:"/\\|?*]', '', v_name).strip(), v_code, v_url])
        except Exception:
            pass

    download_class_video(aula, modulo, folder_path_class, first_folder, authMart, nav_headers, dominio, progress_callback=progress_callback)

    # 3. Native attachments downloads
    _remember_attachments(aula, lesson_json, complementary)

    if aula[4]['anexos']:
        print_color(f"\n[INFO] {len(aula[4]['anexos'])} attachment(s) found for class: {aula[1]}")
        folder_path_class_attach = f"{folder_path_class}/Materials"
        if not os.path.exists(folder_path_class_attach):
            os.makedirs(folder_path_class_attach)
            loga(first_folder, "INFO", f"Materials directory created for class: {str(aula[0])}. {aula[1]}")
        
        anexos_baixados = 0
        anexos_pulados = 0
        anexos_falhos = 0
        attachment_headers = _attachment_api_headers(nav_headers)
        
        for idx, i in enumerate(aula[4]['anexos'], 1):
            anexo_id = i[0]
            anexo_nome = i[1]
            expected_size = _attachment_size(i)
            folder_path_class_attach_file = f"{folder_path_class_attach}/{anexo_nome}"
            
            print(f"  [{idx}/{len(aula[4]['anexos'])}] {anexo_nome}")
            
            if os.path.isfile(folder_path_class_attach_file):
                file_size = os.path.getsize(folder_path_class_attach_file)
                size_matches = expected_size is None or file_size == expected_size
                if file_size > 0 and size_matches:
                    print_color(f"      [OK] Already exists ({file_size} bytes) - skipping")
                    loga(first_folder, "INFO", f"Attachment already exists: {anexo_nome} ({file_size} bytes)")
                    anexos_pulados += 1
                    continue
                print_color("      [WARNING] File exists but is incomplete - re-downloading")
                loga(first_folder, "WARN", f"Incomplete attachment detected, re-downloading: {anexo_nome}")
            
            max_tentativas = 3
            sucesso = False
            
            for tentativa in range(1, max_tentativas + 1):
                try:
                    if tentativa > 1:
                        print_color(f"      [WARNING] Retrying {tentativa}/{max_tentativas}...")
                        time.sleep(2)
                    
                    loga(first_folder, "INFO", f"Downloading attachment: {anexo_nome} (intento {tentativa})")
                    
                    response = None
                    attachment_urls = [
                        f'https://api-club-hot-club-api.cb.hotmart.com/rest/v3/attachment/{anexo_id}/download',
                        f'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v1/attachment/{anexo_id}/download',
                    ]
                    for att_url in attachment_urls:
                        try:
                            r_att = authMart.get(att_url, headers=attachment_headers, timeout=30)
                            if r_att.status_code == 200:
                                response = r_att
                                break
                        except Exception:
                            continue
                    
                    if not response or response.status_code != 200:
                        status = response.status_code if response is not None else 'failed'
                        raise Exception(f"HTTP Error {status}")

                    content_type = (response.headers.get('content-type') or '').lower()
                    if 'json' in content_type or 'text/' in content_type or not content_type:
                        _save_attachment_payload(response.json(), folder_path_class_attach_file)
                    else:
                        _stream_response_to_file(response, folder_path_class_attach_file)
                    
                    file_size = os.path.getsize(folder_path_class_attach_file)
                    if file_size <= 0 or (expected_size is not None and file_size != expected_size):
                        raise Exception(f"Incomplete attachment ({file_size} bytes)")
                    print_color(f"      [OK] Downloaded successfully ({file_size} bytes)")
                    loga(first_folder, "INFO", f"Attachment downloaded: {anexo_nome} ({file_size} bytes)")
                    anexos_baixados += 1
                    sucesso = True
                    break
                except Exception as e:
                    if is_no_space_error(e):
                        raise InsufficientDiskSpaceError(
                            f"Sin espacio en disco al guardar el adjunto '{anexo_nome}' de '{str(aula[0])}. {aula[1]}'. "
                            f"Libera espacio o cambia la carpeta de descargas."
                        ) from e
                    erro_msg = str(e)
                    for secret_marker in ("http://", "https://", "directDownloadUrl", "lambdaUrl"):
                        if secret_marker in erro_msg:
                            erro_msg = "attachment download failed"
                            break
                    loga(first_folder, "ERROR", f"Error downloading attachment {anexo_nome}: {erro_msg}")
                    part_path = folder_path_class_attach_file + ".part"
                    if os.path.exists(part_path):
                        try:
                            os.remove(part_path)
                        except OSError:
                            pass
                    if tentativa == max_tentativas:
                        print_color(f"      [ERROR] FAILED after {max_tentativas} attempts: {erro_msg}")
                        anexos_falhos += 1
                        if os.path.exists(folder_path_class_attach_file):
                            try:
                                os.remove(folder_path_class_attach_file)
                            except OSError:
                                pass
            if sucesso:
                time.sleep(0.5)

        print_color("\n  [SUMMARY] Attachments:")
        print(f"     Downloaded: {anexos_baixados}")
        print(f"     Skipped: {anexos_pulados}")
        if anexos_falhos > 0:
            print_color(f"     Failed: {anexos_falhos}")
        print()

    # 4. Process embedded Google Drive PDFs from HTML description
    if 'desct' in locals() and desct:
        try:
            google_drive_files = extrair_google_drive_urls(desct)
            if google_drive_files:
                print(f"\n{len(google_drive_files)} embedded Google Drive file(s) detected in the HTML content of the class")
                folder_path_class_attach = f"{folder_path_class}/Materials"
                if not os.path.exists(folder_path_class_attach):
                    os.makedirs(folder_path_class_attach)
                
                gdrive_baixados = 0
                gdrive_pulados = 0
                gdrive_falhos = 0
                
                for idx, (file_id, preview_url, download_url, type_hint) in enumerate(google_drive_files, 1):
                    # We look for any existing file starting with gdrive_{file_id}
                    base_name = f"gdrive_{file_id}"
                    existing_files = glob.glob(os.path.join(folder_path_class_attach, f"{base_name}.*"))
                    
                    if existing_files:
                        first_existing = existing_files[0]
                        file_size = os.path.getsize(first_existing)
                        if file_size > 0:
                            print_color(f"  [{idx}/{len(google_drive_files)}] {os.path.basename(first_existing)}")
                            print_color(f"      [OK] Already exists ({file_size} bytes) - skipping")
                            gdrive_pulados += 1
                            continue
                        else:
                            print_color(f"  [{idx}/{len(google_drive_files)}] {os.path.basename(first_existing)}")
                            print_color("      [WARNING] File exists but is empty - re-downloading")
                            try:
                                os.remove(first_existing)
                            except:
                                pass

                    print(f"  [{idx}/{len(google_drive_files)}] {base_name} (downloading...)")
                    print("      [DOWNLOAD] Downloading from Google Drive...")
                    output_path_base = os.path.join(folder_path_class_attach, base_name)
                    
                    success, final_path = baixar_google_drive(file_id, download_url, output_path_base, first_folder)
                    if success:
                        print_color(f"      [OK] Downloaded successfully: {os.path.basename(final_path)}")
                        gdrive_baixados += 1
                    else:
                        print_color("      [ERROR] Download failed")
                        gdrive_falhos += 1
                    time.sleep(1)

                print("\n  [SUMMARY] Google Drive Files:")
                print(f"     Downloaded: {gdrive_baixados}")
                print(f"     Skipped: {gdrive_pulados}")
                if gdrive_falhos > 0:
                    print(f"     Failed: {gdrive_falhos}")
                print()
        except Exception as e_gd:
            loga(first_folder, "ERROR", f"Error processing Google Drive content: {e_gd}")

    # 5. Save external/complementary links in links.txt
    _remember_readings(aula, lesson_json, complementary)

    if aula[5]['links']:
        folder_path_class_attach = f"{folder_path_class}/Materials"
        if not os.path.exists(folder_path_class_attach):
            os.makedirs(folder_path_class_attach)
        print(f"Saving links found for class in\n\t {folder_path_class_attach}")
        loga(first_folder, "INFO", f"Links detected for class {str(aula[0])} {aula[1]}")
        links_path = f"{folder_path_class_attach}/links.txt"
        already = ""
        if os.path.isfile(links_path):
            with open(links_path, encoding="utf-8") as existing:
                already = existing.read()
        with open(links_path, "a", encoding="utf-8") as linkz:
            for i in aula[5]['links']:
                line = f"{i[0]}: {i[1]}\n"
                if line in already:
                    continue
                linkz.write(line)
                already += line
        loga(first_folder, "INFO", "Links saved successfully")


def prompt_download_directory():
    current_dir = os.getenv('DOWNLOAD_DIR', '').strip()
    print("\n=====================================================================")
    print(" === DOWNLOAD LOCATION CONFIGURATION ===")
    print("=====================================================================")
    if current_dir:
        print_color(f"[INFO] Currently configured download path: {current_dir}")
        opc = input("Do you want to change the download destination path? (y/N): ").strip().lower()
        if opc not in ['y', 'yes', 's', 'si']:
            return current_dir

    print("\nWhere do you want to save your downloaded course files?")
    print("1. Root folder of this project (./)")
    print("2. Custom folder path (e.g. /path/to/downloads or C:\\Downloads)")
    choice = input("Select an option (1 or 2, default 1): ").strip() or "1"

    if choice == "2":
        new_path = input("\nEnter the full custom path for downloads:\n> ").strip().strip('"\'')
        if new_path:
            update_env_download_dir(new_path)
            os.environ['DOWNLOAD_DIR'] = new_path
            print_color(f"[SUCCESS] Download location saved in .env: {new_path}")
            return new_path

    update_env_download_dir("")
    os.environ['DOWNLOAD_DIR'] = ""
    print_color("[INFO] Downloads will be saved in the root folder of this project.")
    return ""

def listacursos(authMart, params):
    # (Rest of listacursos body follows)
    """
    Retrieves the list of courses associated with the user's Hotmart account.
    Then navigates the modules, classes, videos, and materials structure to download them.
    """
    check_token_response = authMart.get('https://api-sec-vlc.hotmart.com/security/oauth/check_token', params=params).json()
    
    with open("api_response_debug.json", "w", encoding="utf-8") as f:
        json.dump(check_token_response, f, indent=2, ensure_ascii=False)
    
    produtos = check_token_response.get('resources', [])
    
    if not produtos:
        loga(".", "WARN", "No products found in check_token")
        print_color("\nWARNING: Hotmart API did not return courses automatically.")
        
        try:
            from config_cursos import CURSOS_SUBDOMINIOS
            if CURSOS_SUBDOMINIOS:
                print(f"\nFound {len(CURSOS_SUBDOMINIOS)} course(s) in config_cursos.py file")
                for item in CURSOS_SUBDOMINIOS:
                    sub = item.get("subdomain", "").strip() if isinstance(item, dict) else str(item).strip()
                    pid = str(item.get("productId", "")).strip() if isinstance(item, dict) else "1643794"
                    produtos.append({
                        'resource': {'subdomain': sub, 'productId': pid, 'status': 'ACTIVE'},
                        'roles': ['STUDENT']
                    })
        except ImportError:
            print_color("\nWARNING: config_cursos.py file not found.")

        if not produtos:
            subdominios_manuais = []
            while True:
                subdomain = input("Enter the course subdomain (or press Enter to finish): ").strip()
                if not subdomain:
                    if not subdominios_manuais:
                        print_color("WARNING: No course was added. Exiting...")
                        exit(0)
                    break
                subdominios_manuais.append(subdomain)
            
            for subdomain in subdominios_manuais:
                produtos.append({
                    'resource': {'subdomain': subdomain, 'status': 'ACTIVE'},
                    'roles': ['STUDENT']
                })

    cursosValidos = []
    for idx, i in enumerate(produtos):
        try:
            if i.get('resource', {}).get('status') == "ACTIVE" and "STUDENT" in i.get('roles', []):
                dominio = i['resource']['subdomain']
                authMart.headers['origin'] = f'https://{dominio}.club.hotmart.com'
                authMart.headers['referer'] = f'https://{dominio}.club.hotmart.com'
                authMart.headers['club'] = dominio
                
                try:
                    resp_membership = authMart.get(
                        f'https://api-club-course-consumption-gateway-ga.cb.hotmart.com/v1/user/{dominio}/status',
                        headers={'origin': 'https://hotmart.com', 'referer': 'https://hotmart.com/'},
                        timeout=10
                    )
                    if resp_membership.status_code == 200:
                        i["nome"] = dominio
                    else:
                        resp_legacy = authMart.get(
                            'https://api-club-hot-club-api.cb.hotmart.com/rest/v3/membership?attach_token=false',
                            timeout=10
                        )
                        if resp_legacy.status_code == 200:
                            i["nome"] = re.sub(r'[<>:"/\\|?*]', '', resp_legacy.json().get('name', dominio)).strip()
                        else:
                            i["nome"] = dominio
                except Exception:
                    i["nome"] = dominio
                cursosValidos.append(i)
        except Exception:
            continue
    
    if not cursosValidos:
        print_color("\n[ERROR] Could not connect or validate membership for the provided subdomains.")
        exit(1)

    prompt_download_directory()
    wizard_state = 1
    dominio = ""
    first_folder = ""
    nmcurso = ""
    nav_headers = {}
    estrutura = {}
    modo_descarga = "2"
    clases_a_descargar = []
    todas_las_clases = []
    
    while True:

        if wizard_state == 1:
            cursor_opts = [f"{c['nome']} (subdomain: {c['resource']['subdomain']})" for c in cursosValidos]
            opcao = select_item_cli(cursor_opts, title=f"Cursos disponibles ({len(cursosValidos)} encontrado(s))")
            if opcao == -2:
                continue
            
            nmcurso = slugify(cursosValidos[opcao]['nome'])
            download_dir = os.getenv('DOWNLOAD_DIR', '').strip()
            if download_dir:
                first_folder = os.path.join(download_dir, nmcurso)
            else:
                first_folder = f'{nmcurso}'
            
            if not os.path.exists(first_folder):
                os.makedirs(first_folder)
            
            set_debug_log(first_folder)
            debug(f"=== Starting download session for course: {nmcurso} ===")
                
            dominio = cursosValidos[opcao]['resource']['subdomain']
            authMart.headers['origin'] = f'https://{dominio}.club.hotmart.com/'
            authMart.headers['referer'] = f'https://{dominio}.club.hotmart.com/'
            authMart.headers['club'] = dominio

            nav_headers = {
                'origin': 'https://hotmart.com',
                'referer': 'https://hotmart.com/',
                'x-app-name': 'app-club-consumer_v1.357.2_production'
            }
            prod_id = cursosValidos[opcao].get('resource', {}).get('productId') or cursosValidos[opcao].get('productId') or "1643794"
            nav_headers['x-product-id'] = str(prod_id)

            curso = fetch_course_navigation(authMart, dominio, nav_headers)
            
            estrutura = {}
            x = 0
            for idx_mod, modulo in enumerate(curso['modules'], 1):
                mod_order = modulo.get('moduleOrder') or modulo.get('order') or idx_mod
                mod_name = modulo.get('name') or f"Modulo_{mod_order}"
                mod_name_clean = re.sub(r'[<>:"/\\|?*]', '', mod_name).strip()
                estrutura[mod_order] = {mod_name_clean: []}
                
                paginas = modulo.get('pages') or modulo.get('lessons') or modulo.get('contents') or []
                for idx_page, i in enumerate(paginas, 1):
                    x += 1
                    page_order = i.get('pageOrder') or i.get('order') or idx_page
                    page_name = i.get('name') or i.get('title') or f"Clase_{page_order}"
                    page_hash = i.get('hash') or i.get('id') or i.get('code')
                    
                    aulas = [page_order, re.sub(r'[<>:"/\\|?*]', '', page_name).strip(), page_hash, {'videos': []},
                             {'anexos': []}, {'links': []}]
                             
                    medias = i.get('mediasSrc') or i.get('medias') or []
                    for video in medias:
                        v_name = video.get('mediaName') or video.get('name') or 'video'
                        v_code = video.get('mediaCode') or video.get('code') or video.get('id')
                        v_url = video.get('mediaSrcUrl') or video.get('url') or video.get('src')
                        aulas[3]['videos'].append([re.sub(r'[<>:"/\\|?*]', '', v_name).strip(), v_code, v_url])

                    estrutura[mod_order][mod_name_clean].append(aulas)

            with open(first_folder + '/debug.txt', 'a', encoding='utf-8') as debug_file:
                debug_file.write(str(curso['modules']) + '\n\n\n' + str(estrutura))

            loga(first_folder, "INFO", "Dictionary created successfully, exported as debug.txt")
            loga(first_folder, "INFO", f"Total classes in the course {nmcurso}: {str(x)}")
            
            wizard_state = 2

        elif wizard_state == 2:
            download_modes = [
                "Download ONLY 1 specific class/video (Step-by-step)",
                "Download the ENTIRE course",
                "Download a RANGE of classes (From X to Y)"
            ]
            selected_mode_idx = select_item_cli(download_modes, title="DOWNLOAD MODE")
            if selected_mode_idx == -2:
                wizard_state = 1
                continue
                
            modo_descarga = str(selected_mode_idx + 1)
            
            clases_a_descargar = []
            todas_las_clases = []
            for modulo in estrutura:
                for nome_mod in estrutura[modulo]:
                    for aula_item in estrutura[modulo][nome_mod]:
                        todas_las_clases.append((modulo, nome_mod, aula_item))
            
            wizard_state = 3

        elif wizard_state == 3:
            if modo_descarga == "1":
                class_options = [f"[{nome_mod}] {aula_item[1]}" for (modulo, nome_mod, aula_item) in todas_las_clases]
                idx_clase = select_item_cli(class_options, title="Available classes list")
                if idx_clase == -2:
                    wizard_state = 2
                    continue
                _, _, aula_sel = todas_las_clases[idx_clase]
                clases_a_descargar.append(aula_sel[2])
                print_color(f"[INFO] Starting download for class: '{aula_sel[1]}'")
                break
                
            elif modo_descarga == "3":
                total_clases = len(todas_las_clases)
                class_names = [f"[{nome_mod}] {aula_item[1]}" for (modulo, nome_mod, aula_item) in todas_las_clases]
                
                desde = input_number_cli(
                    f"Start downloading from class number? (1 to {total_clases}):",
                    1, total_clases, title="Class Range Selection", options=class_names
                )
                if desde == -2:
                    wizard_state = 2
                    continue
                desde = desde - 1
                
                hasta = input_number_cli(
                    f"Download up to class number? ({desde + 1} to {total_clases}):",
                    desde + 1, total_clases, title="Class Range Selection", options=class_names
                )
                if hasta == -2:
                    wizard_state = 2
                    continue
                hasta = hasta - 1
                
                for i in range(desde, hasta + 1):
                    _, _, aula_sel = todas_las_clases[i]
                    clases_a_descargar.append(aula_sel[2])
                break
            else:
                break

    # Loop through course components and download assets
    for moduloOrder in estrutura:
        for modName in estrutura[moduloOrder]:
            
            # Check if directory should be skipped in selective download
            if (modo_descarga == "1" or modo_descarga == "3"):
                clases_filtradas = [a for a in estrutura[moduloOrder][modName] if a[2] in clases_a_descargar]
                if not clases_filtradas:
                    continue
            
            folder_path = f'{first_folder}/{slugify(str(moduloOrder))}_{slugify(modName)}'
            if not os.path.exists(folder_path):
                os.makedirs(folder_path)
                loga(first_folder, "INFO", f"Created module directory: {str(moduloOrder)}.{modName}")

            for aula in estrutura[moduloOrder][modName]:
                if (modo_descarga == "1" or modo_descarga == "3") and aula[2] not in clases_a_descargar:
                    continue

                folder_path_class = f"{folder_path}/{slugify(str(aula[0]))}.{slugify(aula[1])}"
                print_color(f"[INFO] Verifying class: {folder_path_class}")
                if not os.path.exists(folder_path_class):
                    os.makedirs(folder_path_class)
                    loga(first_folder, "INFO", f"Created class directory: {slugify(str(aula[0]))}.{slugify(aula[1])}")

                download_class_assets(aula, modName, folder_path_class, first_folder, authMart, nav_headers, dominio)


if __name__ == '__main__':
    listacursos(*autenticacao())
