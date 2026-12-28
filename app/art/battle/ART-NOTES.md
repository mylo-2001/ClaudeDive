# Battle environments

All scenery and key art are AI-generated with OpenAI ImageGen. Sharp was used
to extract painted elements, assemble full-size transparent PNG working layers,
resize, encode WebP and check the exported files. The five hex colors per
arena are sRGB paint anchors. Shading, texture and antialiasing add intermediate tones.

| File stem | Arena | Light from | Five colors | Three layers, bytes |
| --- | --- | --- | --- | ---: |
| 01-tide-pool | Tide pool at sunrise · default | Left, low through rock arch | `#102E37` `#427477` `#D56D59` `#FFC2A2` `#FFF0C3` | 268244 |
| 02-deep-sea | Deep sea glow garden | Upper right | `#061B38` `#0B3459` `#106470` `#39BAAE` `#A7F3B9` | 189394 |
| 03-rooftop | Rain on the rooftop | Upper left | `#0B0D23` `#242044` `#575480` `#DE6282` `#FFAB90` | 159970 |
| 04-ice-cave | Frozen waterfall | Upper right | `#11466C` `#4088BD` `#81DCEA` `#C9E4F6` `#FAFBEE` | 230900 |
| 05-coral-temple | Half-sunken coral temple | Upper right | `#234D40` `#83B596` `#D6F4DD` `#F8EBC4` `#E16B50` | 249770 |
| 06-creator | The creator's submerged throne hall | Upper left | `#101516` `#222427` `#6B492A` `#C38B40` `#FFDB8F` | 268978 |

## Placement

Each arena uses three registered 2000 × 1000 WebPs. Append the suffixes
below to the stem. Draw at the same origin. Keep vertical registration fixed.

1. `-back.webp` is the opaque distant environment. Move it slowest.
2. `-middle.webp` is the stage. The first opaque row is **850**, exactly
   85% from the top at every x. Keep it aligned with the playfield.
3. Draw fighters with feet at y = 425 on the 1000 × 500 viewport when
   grounded. Subtract the rules engine's positive jump height from 425.
4. `-front.webp` contains near-edge ornaments. It can move fastest.
   Columns 300–1699 inclusive are fully transparent at rest.

Allow for overscan when moving full-width layers horizontally. The edges
are unique and do not tile. Arena 06 is intended for the creator alone.
The host application owns unlocks and availability. These files contain
no access controls.

`battle-key-art.webp` is a separate 1920 × 1080 GitHub illustration.
Place the two fighters near 32% and 68% width, feet around 68% height.

## Visual checks

Compared all six at 1000 × 500 using two unoutlined 120 px grey silhouettes
at the default starting positions. Regenerated the rooftop with a darker
indigo gap and the temple with pale lagoon mist to improve separation.
The temporary previews and figures are excluded from the assets. Checked
decoded dimensions, opacity, ground registration, clear foreground centres
and the 400,000-byte budget per arena. Live parallax and final fighter
colors still need review in the game window.
