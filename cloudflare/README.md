# Protected VidAPI wrapper

`player-proxy.mjs` is deployed separately from Vercel as the Cloudflare Worker `aidan-player-proxy`. Deployment metadata and the existing route are recorded in `player-proxy.deploy.json`. Use the Cloudflare connector's Workers script upload API with multipart module content, and preserve the recorded route.

Only `edu.aidan.im/__player/*` is intercepted. The production catalog returns `/__player/embed/movie/{id}` and `/__player/embed/tv/{id}/{season}/{episode}`. The Worker fetches the fixed, original wrapper path on the same hostname; the source-token endpoint, inner player, assets, subtitles and video streams are served directly by the provider.

The proxy removes the recognized outer popup bundle and its sandbox rejection check, then applies a CSP sandbox without popup or top-navigation permissions. Those restrictions also apply to nested player frames. No premium entitlement, access token, CAPTCHA, rate limit or source authorization is altered. Responses are never cached. Unknown wrapper layouts fail closed with HTTP 502; do not fall back to unfiltered content.

The parser depends on provider markup and must be retested after upstream changes. `/__player/test` is an unlisted, noindex movie/TV smoke-test page. Initial Edge tests confirmed movie playback and TV playback progressing to 11 seconds, with no ad tab opening. Native accessibility/screenshot controls were used because the provider's own devtools detector blanks its inner player during DOM inspection.

Run `node --test tests/player-proxy.test.mjs tests/catalog.test.mjs` before uploading a revision. After upload, verify the response CSP, absent popup bundle, movie/TV playback, and the live catalog URLs. A Vercel deployment does not update the Worker automatically.
