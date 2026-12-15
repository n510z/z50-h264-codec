# D4: web sources (access date 2026-12-04)

[Русская версия](d4-userspace-links.ru.md)

> Archival document. Original: Z:\proshivka\isledovania\2026-12-04-video-playback\d4-userspace\LINKS.md.


## V4L2 / kernel
- Stateful decoder API: https://docs.kernel.org/userspace-api/media/v4l/dev-decoder.html
  (OUTPUT = compressed stream, CAPTURE = NV12-class; V4L2_EVENT_SRC_CH_RESOLUTION; drain via V4L2_DEC_CMD_STOP + V4L2_BUF_FLAG_LAST; seek = STREAMOFF/STREAMON on OUTPUT only; mmap of the CAPTURE buffers is allowed)
- Stateless (for comparison): https://docs.kernel.org/userspace-api/media/v4l/dev-stateless-decoder.html

## GStreamer
- v4l2h264dec (stateful, plugin video4linux2 in gst-plugins-good; in bookworm armel 1.22.0-5+deb12u3):
  https://gstreamer.freedesktop.org/documentation/video4linux2/v4l2h264dec.html
- v4l2h264sldec (stateless, plugin v4l2codecs in gst-plugins-bad):
  https://gstreamer.freedesktop.org/documentation/v4l2codecs/v4l2slh264dec.html
- Overview of the stateless decoders (OSS Korea talk): https://hosted-files.sched.co/osskorea2026/6c/v4l2_stateless_decoder_en.pdf
- kmssink (gst-plugins-bad, plugin kms; present in bookworm armel, the package depends on libdrm2):
  https://gstreamer.freedesktop.org/documentation/kms/kmssink.html
- GStreamer 1.22 (improved support of hardware decoders): https://www.collabora.com/news-and-blog/news-and-events/gstreamer-122-bigger-better.html

## mpv / ffmpeg
- mpv manual (vo=drm "Does not support hardware acceleration", vo=x11 fallback, hwdec drm/drm-copy require vo=gpu):
  https://mpv.io/manual/stable/
- mpv vo.rst (master): https://raw.githubusercontent.com/mpv-player/mpv/master/DOCS/man/vo.rst
- v4l2m2m-copy works without EGL (copies frames into RAM): https://docs.radxa.com/en/dragon/q8b/system-config/mpv
- Example of v4l2m2m+X11 problems: https://github.com/mpv-player/mpv/issues/8552
- ffmpeg 5.1.9 configure: v4l2_m2m in HWACCEL_AUTODETECT_LIBRARY_LIST (built by default when linux/videodev2.h is present; v4l2_m2m_deps="linux_videodev2_h sem_timedwait"):
  https://raw.githubusercontent.com/FFmpeg/FFmpeg/n5.1.9/configure
- aac_fixed (integer AAC decoder) and opus (native, fixed-point) — the same configure.
- NEON gaps of h264 on ARMv7 (an example of a slow pure C path): https://code.ffmpeg.org/FFmpeg/FFmpeg/issues/24871
- HWAccelIntro: https://trac.ffmpeg.org/wiki/HWAccelIntro

## WebKitGTK / web media
- MSE in WebKitGTK (upstreaming 2.18-2.20): https://eocanha.org/blog/2017/03/20/media-source-extensions-upstreaming-from-wpe-to-webkitgtk
- EME on the GStreamer ports: https://blogs.igalia.com/xrcalvar/2020/09/02/serious-encrypted-media-extensions-on-gstreamer-based-webkit-ports

## Debian bookworm armel (checked on packages.debian.org on 2026-12-04)
- mpv 0.35.1-4: https://packages.debian.org/bookworm/armel/mpv
- ffmpeg 5.1.9: https://packages.debian.org/bookworm/armel/ffmpeg
- yt-dlp 2023.03.04-1 (arch all): https://packages.debian.org/bookworm/yt-dlp
- gstreamer1.0-plugins-good 1.22.0: https://packages.debian.org/bookworm/armel/gstreamer1.0-plugins-good
- gstreamer1.0-plugins-base 1.22.0: https://packages.debian.org/bookworm/armel/gstreamer1.0-plugins-base
- gstreamer1.0-plugins-bad 1.22.0 (kmssink, depends on libdrm2): https://packages.debian.org/bookworm/armel/gstreamer1.0-plugins-bad
- gstreamer1.0-libav 1.22.0: https://packages.debian.org/bookworm/armel/gstreamer1.0-libav
- libdrm2 2.4.114: https://packages.debian.org/bookworm/armel/libdrm2
- weston 10.0.1-1: https://packages.debian.org/bookworm/armel/weston
- libwebkit2gtk-4.1-0 2.50.6 (armel; depends on gstreamer base+good, recommends bad+libav):
  https://packages.debian.org/bookworm/armel/libwebkit2gtk-4.1-0
- quickjs — NOT in bookworm ("Package not available"): https://packages.debian.org/bookworm/quickjs

## yt-dlp and JS runtimes
- README (yt-dlp-ejs "Required for full YouTube support"; runtimes deno/node/quickjs/bun, by default only deno):
  https://raw.githubusercontent.com/yt-dlp/yt-dlp/master/README.md
- EJS wiki (EJS replaced jsinterp and PhantomJS, for YouTube they are no longer used):
  https://github.com/yt-dlp/yt-dlp/wiki/EJS
- Releases (the latest one is 2026.11.23): https://github.com/yt-dlp/yt-dlp/releases

## Invidious / Piped (state in 2026)
- The list of public instances has shrunk to ~3; the project recommends self-hosting: https://docs.invidious.io/instances
- "Is Piped dead? Answer: yes": https://github.com/TeamPiped/Piped/issues/4257

## Performance of comparable systems (YouTube/CPU)
- Pi 4 2GB: 480p stable, 720p60 stutters, h264ify 360p/480p without stutters:
  https://forums.raspberrypi.com/viewtopic.php?t=380965
- Pi 3: chromium is choppy, fixed by h264ify: https://raspberrypi.stackexchange.com/questions/50337/youtube-video-choppy-while-playing-on-my-pi-3-browser
- Pi 2: discussion of hardware 720p casting: https://www.reddit.com/r/raspberry_pi/comments/td77rd/cast_youtube_to_pi_2_with_hw_accelerated_720p
- Pi 4 firmware: software H.264 720p at ~243 fps (4xA72+NEON) — the reference point for recalculation:
  https://github.com/raspberrypi/firmware/issues/1238
- Browsers on the Pi: https://community.element14.com/products/raspberry-pi/b/blog/posts/your-browser-is-slowing-you-down-raspberry-pi-browsers-finding-the-best-performance-on-32bit-and-64bit-raspberry-pi-os

## CPU classes
- https://en.wikipedia.org/wiki/ARM_Cortex-A7 (1.9 DMIPS/MHz)
- https://en.wikipedia.org/wiki/ARM11 (no NEON, Pi 1/Zero)
- https://en.wikipedia.org/wiki/Raspberry_Pi_2 (4xA7@900, NEON)
