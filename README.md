<div align="center">

# Real Glass & Water

**Realistic glass and water for Cities: Skylines.**

<!-- Hero image: a skyline of glass towers over the water at sunset, e.g.
<img src="Workshop/Screenshots/hero.jpg" width="720" alt="Glass towers reflected in the water"> -->

[![Cities: Skylines](https://img.shields.io/badge/Cities%3A%20Skylines-mod-01ABF8)](https://store.steampowered.com/app/255710/Cities_Skylines/)
[![Steam Workshop](https://img.shields.io/badge/Steam%20Workshop-subscribe-1b2838?logo=steam)](https://steamcommunity.com/sharedfiles/filedetails/?id=3823419476)
[![Requires Harmony](https://img.shields.io/badge/requires-Harmony-blue)](https://steamcommunity.com/sharedfiles/filedetails/?id=2040656402)
![Platforms](https://img.shields.io/badge/platforms-Windows%20%C2%B7%20Mac%20%C2%B7%20Linux-lightgrey)
![Languages](https://img.shields.io/badge/languages-EN%20%C2%B7%20ES%20%C2%B7%20FR%20%C2%B7%20ZH-informational)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

</div>

Real glass on every building (Procedural Objects included) and vehicle, reflecting the city and a
live sky, with reflections, waves and foam on the water and rooms behind the windows at night.

**Install:** subscribe on the [Steam Workshop](https://steamcommunity.com/sharedfiles/filedetails/?id=3823419476)
(it needs [Harmony](https://steamcommunity.com/sharedfiles/filedetails/?id=2040656402)). Without
Steam, unzip a [release](../../releases) into `%LOCALAPPDATA%\Colossal Order\Cities_Skylines\Addons\Mods\`.
**F8** opens the panel, in the game and in the Asset Editor, and **Alt+G** then a click on a
building gives that building its own glass.

> [!NOTE]
> The defaults were tested on a vanilla game with no LUT, so they might look too strong with one.
> Adjust them in the panel to your liking.

## Features

- **Glass**: on every building at every distance, wherever the asset's own textures put it. 10
  kinds of real architectural glass or a color of your own, reflecting the city, the buildings
  around it and a live sky with [Volumetric Weather](https://steamcommunity.com/sharedfiles/filedetails/?id=3805863507)'s
  clouds. Panes bend the reflections like on a real facade.
- **Rooms**: detailed rooms behind the windows, or plain colors if you prefer, picked by the building's kind, with lights that
  turn on and off with the time of day.
- **Water**: the sky and the city reflected in it, ocean waves that follow the weather, sun and
  moon glitter, foam along the shores and on wave fronts, and an underwater view.
- **Vehicles**: real glass on every vehicle's windows and a clear coat on the paint.
- **Settings**: one panel for everything, your own glass for any building asset, 4 panel looks,
  and English, Spanish, French and Simplified Chinese.

## Settings

The panel's Glass, Interiors, Water and Vehicles tabs each have a switch at the top to turn that
part of the mod off, and every row has a reset icon. A building's own glass (Alt+G) applies to
every copy of that asset in every city, and is kept in `RealGlassAssets.xml`, never in your save.
The mod's options (Options → Real Glass & Water) set the language, the keys, the panel look, where
the button goes, how far **Glass on** reaches and the live sky's detail.

**Asset creators:** press F8 in the Asset Editor to ship your own glass with your asset (a
`RealGlassDefinition.xml`). By default, 70% specular or brighter in your `_s` map counts as glass,
so keep metal below that. Windows lit in your `_i` map count too, and LODs need their own
`_lod_s`.

## Performance

Most of the cost is on the graphics card and grows with your resolution, the reflections in the
glass and the water costing the most. Video memory is roughly 300 MB at 1080p and close to 1 GB at
4K with everything on. To make it lighter, in this order: **Glass on** near buildings only, a lower
**Reflection quality** without **Neighbors' facades**, no **Water reflections**, no **Parallax
interiors**, then lower **Sky detail** and **Sky updates**.

## Compatibility

Windows (Direct3D 11 or OpenGL), Mac (Metal) and native Linux (OpenGL 3.3). Proton and the Steam
Deck run the Windows version. [Unified UI](https://steamcommunity.com/sharedfiles/filedetails/?id=2966990700)
is optional. **You can safely unsubscribe:** the save only keeps the foam you painted and Dynamic
dirt's level, a few KB that the game carries along without the mod.

Known issues:

- **Rooms that don't line up, or glass in the wrong places**: some buildings' textures don't allow
  it. Press Alt+G, click the building, and turn off **Parallax interiors** or lower **Strength**
  for it.
- **Flickering** with TAA (as in Render It!): try another anti-aliasing method.
- **Reflections are approximate**: they're traced through what's on screen, since the game has no
  ray tracing.
- **The glass pauses** in info views and while the Snapshot tool is in use.
- **Only one copy runs**: if the mod is installed twice, the second copy turns itself off and tells
  you.

## Reporting a bug

[Open an issue](../../issues) with what happened, the game's log and the mod's log. Both start fresh
at every launch, so copy them before restarting the game.

- **The game's log**: `output_log.txt` in the game's `Cities_Data` folder (Steam → Manage → Browse
  local files). On a Mac `~/Library/Logs/Unity/Player.log`, on Linux
  `~/.config/unity3d/Colossal Order/Cities_Skylines/Player.log`.
- **The mod's log**: `RealGlass.log`, after ticking **Detailed logging** in the options, and your
  `RealGlass.xml`. Both are in the game's data folder: `%LOCALAPPDATA%\Colossal Order\Cities_Skylines`
  on Windows, `~/Library/Application Support/Colossal Order/Cities_Skylines` on a Mac,
  `~/.local/share/Colossal Order/Cities_Skylines` on Linux.

## Translations

The texts are in [`RealGlass/Localization`](RealGlass/Localization). They were translated with AI,
so corrections from native speakers are welcome. To add a language, copy `en.xml` under the game's
code for it (`de`, `ko`, `pl`, `pt` or `ru`) and translate it.

## Building

Clone with `--recurse-submodules`, then `dotnet build RealGlass/RealGlass.csproj` (it deploys to
the game's Mods folder). The compiled shaders are in the repo; after changing one, run
`.\build-bundle.ps1 -Only win` (Unity 5.6.6). Details in [BUILDING.md](BUILDING.md).

## Credits

The screen-space ray tracer is adapted from Morgan McGuire and Michael Mara's code (BSD 2-Clause).
Everything else was written for this mod after published work, all credited in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). The rooms are made with
[Poly Haven](https://polyhaven.com)'s CC0 materials, models and panoramas, and the icons are based on
[Lucide](https://lucide.dev)'s (ISC). Includes UnifiedUILib by kianzarrin and CitiesHarmony.API by
boformer, thanks to both.

This mod was made with substantial help from AI. I set the goals, made the design decisions, and
did all of the in-game testing and tuning.

## License

[MIT](LICENSE), copyright © 2026 ant8163, except the screen-space ray tracer (BSD 2-Clause, see
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)).

<sub>Cities: Skylines is © Colossal Order Ltd., published by Paradox Interactive AB. This is an
unofficial fan-made mod; the repository holds no game code or assets.</sub>
