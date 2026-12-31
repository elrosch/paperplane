# Changelog

What's new in each PaperPlane release, newest first, for the system and its menu together. Each section is also
that release's notes on GitHub. A release's tag is `vMAJOR.MINOR.PATCH`, in this repository and the menu's.

## 0.3.0 (2026-12-31)

Update from Settings > General > Update, or write the image to a new card.

### New
- New systems: Amiga and Nintendo DS. The Amiga needs your own Kickstart files in `Bios/amiga`. Controls and files: https://paperplane.gg/docs/amiga-and-nintendo-ds.html
- Choose the emulator for Game Boy Advance, Super Nintendo, Nintendo 64, PSP, Amiga and Nintendo DS, with Mupen64Plus-Next for Nintendo 64. Settings > General > Emulators.
- Search: press X on the systems page or in a game list to find games in every system as you type.
- PICO-8: install your own copy to play in the real PICO-8, with Splore. Settings > Apps > Install PICO-8.
- Game picture: show box art, 3D box, screenshot, title screen, logo or a mix in the preview. Settings > Appearance.
- Box art, videos and game details from ES-DE, and pictures and videos other systems keep in `images`, `videos` or `Imgs`, are shown as they are.
- SD card 2: ext4 cards work too.

### Better
- Low volume levels are quieter. Level 1 was too loud, most of all on Anbernic devices.
- Game Boy Advance games now run in mGBA. To go back, choose gpSP in Settings > General > Emulators.
- Settings: power and time options have their own pages, and some names are clearer.
- Scraper: ROM hacks get their own name, and it can download 3D boxes, title screens and logos.

### Fixed
- Anbernic devices: pressing Reset during sleep could leave the device dead until its battery was disconnected.
- SD card 2 was sometimes not read at start-up.
- Scraper: some popular games, such as Super Mario World, always failed.

### Devices
- In testing: R36 Plus.

### Updating
- Anbernic devices: after updating, turn the device off or restart it once from the menu, with the battery at 10 % or more or the charger connected. The Reset fix is installed at that moment.
- In-game saves are kept. Save states move into a folder for each emulator, and open only in the emulator that made them. 0.2.0 does not find them there if you go back.
- If you use a low volume, you may need to turn it up a little.
- From 0.1.0: game folders get new names once, for example `Roms/GBA` becomes `Roms/gba`. Read the 0.2.0 notes first if you use Syncthing or a second card.

## 0.2.0 (2026-12-27)

This is a beta. Update from Settings > General > Update, or write the image to a new card.

### New
- RetroAchievements and offline RetroAchievements. Settings > Apps > RetroAchievements.
- SD card 2: A games card from muOS, knulli, NextUI, ArkOS or dArkOS works as it is, and most in-game saves carry over.
- New systems: Arcade, Neo Geo, Atari 2600 and Atari Lynx.
- Change games without leaving the one you are in: Menu + Select (F + Select on the A10 Mini V4 and R36S).
- D-pad as stick, for games that need an analog stick: Menu + A (F + A).
- Tap to power: a short press turns the device on (Allwinner H700 devices). Settings > General.
- Game lists show scraped names, and Left and Right open the previous or next system.

### Better
- Faster start-up: under 1 second from the power LED to the menu on the RG SP.
- Scraper: it no longer gets stuck and shows the game it is working on
- Clearer settings
- A newer in-game save is no longer replaced by an older resume state.

### Fixed
- Bluetooth sometimes did not start.
- The D-pad could get stuck in the menu.

### Devices
- Moved to supported: Anbernic RG34XX SP, RG35XX SP, RG35XX H, RG35XX Pro and RG CubeXX.

### Updating from 0.1.0
- Set Settings > General > Update channel to Beta to find this version over Wi-Fi.
- Game folders get new names once, for example `Roms/GBA` becomes `Roms/gba`. Your games, saves and settings are kept.
- With Syncthing: wait for "Up to date" on every device, then turn it off on all of them. Update them all, start each one twice, and turn Syncthing on again. On a computer, rename its folders by hand first.
- Moving games to a second card: Update first and start the device twice, then copy your folders.
- Going back to 0.1.0 shows empty game lists, because it doesn't know the new folder names.

## 0.1.0 (2026-12-21)

The first public release of PaperPlane, a fast-booting custom firmware for small Linux handhelds. This is a beta.

### Devices
- Supported: A10 Mini V4, R36S V30, Anbernic RG SP, RG34XX, RG40XXH and RG28XX.
- In testing: R36S universal, R36H Pro Max, Anbernic RG35XX Pro, RG34XXSP, RG40XXV, RG35XXSP, RG35XX Plus, RG35XXH
  and RG CubeXX. Their images have not been confirmed on the device yet; reports are welcome.
- R36S universal is for genuine R36S boards with Panel 4. Panel 0 boards and clones are not supported; on a clone its
  image can damage the device.

### Highlights
- Power-on to the menu in under 2 seconds.
- Sleep and wake, and resume into the last game.
- Games in RetroArch; PSP games in standalone PPSSPP.
- Themes: Hangar - List, Hangar - Grid, Art Book Next, Pixel and Cart, with box art, labels and video previews.
- Scraper: box art, labels and video previews downloaded over Wi-Fi.
- Recent games and a game switcher.
- Wi-Fi, SSH, file transfer, Tailscale and Syncthing.
- Bluetooth controllers and headphones, and HDMI output with sound (Allwinner H700 devices).
- Ports through PortMaster.
- English, Español, Português (Brasil) and 简体中文.
- Updates from Settings > Update, online or from a file on the card.

### Updates
For beta updates, set Settings > General > Update channel to Beta.
