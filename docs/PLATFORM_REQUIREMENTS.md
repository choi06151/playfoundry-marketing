# 플랫폼별 요구사항

`marketingstudio/data/platform_specs.json` 에서 만든 표입니다. 게시 전에는 출처 페이지를 다시 확인하세요. 확인한 지 90일이 지난 항목은 QA 가 알려 줍니다.
`official` 은 확인일에 공식 페이지에서 읽은 값, `secondary` 는 2차 출처, `unverified` 는 확인하지 못한 값입니다.

## app_store

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `app_store.app_icon` | 1024×1024 (exact) | png | - | official | 2026-12-28 | [링크](https://developer.apple.com/design/human-interface-guidelines/app-icons) |
| `app_store.iphone_screenshot_medium` | 1206×2622 (exact) | png, jpg, jpeg | - | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) |
| `app_store.iphone_screenshot_large` | 1320×2868 (exact) | png, jpg, jpeg | - | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) |
| `app_store.iphone_duo_outer_screenshot` | 1398×2034 (exact) | png, jpg, jpeg | - | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) |
| `app_store.iphone_duo_inner_screenshot` | 2007×2853 (exact) | png, jpg, jpeg | - | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) |
| `app_store.ipad_screenshot_13` | 2064×2752 (exact) | png, jpg, jpeg | - | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) |
| `app_store.app_preview_iphone` | 886×1920 (exact) | mov, m4v, mp4 | 15–30 | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/app-preview-specifications/) |
| `app_store.app_preview_ipad` | 1200×1600 (exact) | mov, m4v, mp4 | 15–30 | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/app-preview-specifications/) |
| `app_store.product_page_header_image` | 3840×1646 (exact) | png | - | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/creative-assets-specifications/) |
| `app_store.search_results_image` | 3840×2560 (exact) | png, jpg, jpeg | - | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/creative-assets-specifications/) |
| `app_store.universal_creative_image` | 5244×2950 (exact) | png | - | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/creative-assets-specifications/) |
| `app_store.product_page_header_video` | 3840×1646 (exact) | mov, m4v, mp4 | 5–30 | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/creative-assets-specifications/) |
| `app_store.search_results_video` | 3840×2560 (exact) | mov, m4v, mp4 | 5–30 | official | 2026-12-28 | [링크](https://developer.apple.com/help/app-store-connect/reference/app-information/creative-assets-specifications/) |

## bilibili

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `bilibili.cover` | 1200×900 (recommended) | - | - | secondary | 2026-12-28 | [링크](https://noobclaw.com/cn/blog/bilibili-video-size-aspect-ratio-2026/) |
| `bilibili.video` | 1920×1080 (recommended) | - | –36000 | secondary | 2026-12-28 | [링크](https://noobclaw.com/cn/blog/bilibili-video-size-aspect-ratio-2026/) |

## douyin

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `douyin.video` | - | mp4, webm | –900 | official | 2026-12-28 | [링크](https://open.douyin.com/platform/resource/docs/openapi/video-management/douyin/create/upload/) |

## google_play

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `google_play.app_icon` | 512×512 (exact) | png | - | official | 2026-12-28 | [링크](https://developer.android.com/distribute/google-play/resources/icon-design-specifications) |
| `google_play.feature_graphic` | 1024×500 (exact) | png, jpg | - | official | 2026-12-28 | [링크](https://support.google.com/googleplay/android-developer/answer/9866151) |
| `google_play.phone_screenshot_landscape` | 1920×1080 (recommended) | png, jpg | - | official | 2026-12-28 | [링크](https://support.google.com/googleplay/android-developer/answer/9866151) |
| `google_play.phone_screenshot_portrait` | 1080×1920 (recommended) | png, jpg | - | official | 2026-12-28 | [링크](https://support.google.com/googleplay/android-developer/answer/9866151) |
| `google_play.tablet_screenshot` | 1920×1080 (minimum) | png, jpg | - | official | 2026-12-28 | [링크](https://support.google.com/googleplay/android-developer/answer/9866151) |
| `google_play.preview_video` | - | - | - | official | 2026-12-28 | [링크](https://support.google.com/googleplay/android-developer/answer/9866151) |

## instagram

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `instagram.reels_video` | 1080×1920 (recommended) | mp4, mov | 3–900 | official | 2026-12-28 | [링크](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media) |
| `instagram.reels_ad_video` | 1440×2560 (recommended) | mp4, mov | –900 | official | 2026-12-28 | [링크](https://www.facebook.com/business/ads-guide/update/video/instagram-reels) |
| `instagram.reels_cover` | - | - | - | unverified | 2026-12-28 | [링크](https://help.instagram.com/1038071743007909) |

## itch

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `itch.cover_image` | 630×500 (minimum) | - | - | official | 2026-12-28 | [링크](https://itch.io/docs/creators/getting-started) |
| `itch.screenshot` | - | - | - | official | 2026-12-28 | [링크](https://itch.io/docs/creators/getting-started) |

## steam

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `steam.header_capsule` | 920×430 (exact) | - | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/standard) |
| `steam.small_capsule` | 462×174 (exact) | - | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/standard) |
| `steam.main_capsule` | 1232×706 (exact) | - | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/standard) |
| `steam.vertical_capsule` | 748×896 (exact) | - | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/standard) |
| `steam.library_capsule` | 600×900 (exact) | - | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/libraryassets) |
| `steam.library_header` | 920×430 (exact) | - | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/libraryassets) |
| `steam.library_hero` | 3840×1240 (exact) | png | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/libraryassets) |
| `steam.library_logo` | 1280×720 (minimum) | png | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/libraryassets) |
| `steam.screenshot` | 1920×1080 (minimum) | - | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/standard) |
| `steam.page_background` | 1438×810 (exact) | - | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/standard) |
| `steam.community_icon` | 184×184 (exact) | jpg | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/community) |
| `steam.shortcut_icon` | 256×256 (exact) | ico, png | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/assets/community) |
| `steam.trailer_video` | 1920×1080 (recommended) | mp4, mov, wmv | - | official | 2026-12-28 | [링크](https://partner.steamgames.com/doc/store/trailer) |

## taptap

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `taptap.icon` | 512×512 (minimum) | png, jpg | - | official | 2026-12-28 | [링크](https://developer.taptap.cn/docs/en/store/release/publish/material/) |
| `taptap.screenshot_landscape` | 1280×720 (minimum) | png, jpg | - | official | 2026-12-28 | [링크](https://developer.taptap.cn/docs/en/store/release/publish/material/) |
| `taptap.screenshot_portrait` | 720×1280 (minimum) | png, jpg | - | official | 2026-12-28 | [링크](https://developer.taptap.cn/docs/en/store/release/publish/material/) |
| `taptap.gameplay_video` | - | mp4, mov | 15–1800 | official | 2026-12-28 | [링크](https://developer.taptap.cn/docs/en/store/release/publish/material/) |
| `taptap.trailer_video` | 1920×1080 (minimum) | mp4, mov | 15– | official | 2026-12-28 | [링크](https://developer.taptap.cn/docs/en/store/release/publish/material/) |
| `taptap.banner_16_9` | 1920×1080 (minimum) | png, jpg | - | official | 2026-12-28 | [링크](https://developer.taptap.cn/docs/en/store/release/publish/material/) |
| `taptap.cover_1_1` | 1440×1440 (minimum) | png, jpg | - | official | 2026-12-28 | [링크](https://developer.taptap.cn/docs/en/store/release/publish/material/) |
| `taptap.intl_cover` | 1920×1080 (minimum) | png, jpg | - | official | 2026-12-28 | [링크](https://developer.taptap.io/docs/store/store-material/) |
| `taptap.intl_video` | 1920×1080 (minimum) | mp4 | –60 | official | 2026-12-28 | [링크](https://developer.taptap.io/docs/store/store-material/) |

## tiktok

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `tiktok.video` | 1080×1920 (recommended) | mp4, webm, mov | –600 | official | 2026-12-28 | [링크](https://developers.tiktok.com/doc/content-posting-api-media-requirements) |
| `tiktok.ad_in_feed_video` | 540×960 (minimum) | mp4, mov, mpeg, 3gp, avi | –600 | official | 2026-12-28 | [링크](https://ads.tiktok.com/help/article/tiktok-auction-in-feed-ads) |

## wechat_minigame

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `wechat_minigame.share_image` | 5:4 | - | - | official | 2026-12-28 | [링크](https://developers.weixin.qq.com/minigame/dev/api/share/wx.onShareAppMessage.html) |
| `wechat_minigame.timeline_share_image` | - | - | - | unverified | 2026-12-28 | [링크](https://developers.weixin.qq.com/minigame/dev/api/share/wx.onShareTimeline.html) |
| `wechat_minigame.icon` | - | - | - | unverified | 2026-12-28 | [링크](https://developers.weixin.qq.com/doc/oplatform/openApi/miniprogram-management/basic-info-management/api_setheadimage.html) |

## x

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `x.image` | - | jpg, png, gif, webp | - | official | 2026-12-28 | [링크](https://docs.x.com/x-api/media/quickstart/best-practices) |
| `x.video` | 1280×720 (recommended) | mp4 | 0.5–1200 | official | 2026-12-28 | [링크](https://docs.x.com/x-api/media/quickstart/best-practices) |

## youtube

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `youtube.thumbnail` | 3840×2160 (minimum) | jpg, png | - | official | 2026-12-28 | [링크](https://support.google.com/youtube/answer/72431) |
| `youtube.video` | 1920×1080 (recommended) | mp4 | –900 | official | 2026-12-28 | [링크](https://support.google.com/youtube/answer/1722171) |

## youtube_shorts

| 규격 id | 크기 | 형식 | 길이(초) | 상태 | 확인일 | 출처 |
|---|---|---|---|---|---|---|
| `youtube_shorts.video` | 1080×1920 (recommended) | mp4 | –180 | official | 2026-12-28 | [링크](https://support.google.com/youtube/answer/15424877) |
| `youtube_shorts.thumbnail` | 2160×3840 (minimum) | jpg, png | - | official | 2026-12-28 | [링크](https://support.google.com/youtube/answer/72431) |
