# WPSD Palisade API — endpoint inventory

OpenAPI 2.0 · title=WPSD Palisade API v1.0 · basePath=/api/v1 · 399 operations · 334 paths


## tag: Auth

- `POST   /auth/password-check` — Check a new owner password

## tag: admin

- `GET    /admin/host` — Hostname and time zone
- `POST   /admin/hostname` — Rename the device
- `POST   /admin/power` — Reboot or power off
- `GET    /admin/reset` — Device Reset: what would be reset
- `POST   /admin/reset` — Device Reset
- `GET    /console` — Console
- `GET    /console/status` — Console status
- `GET    /license` — License
- `POST   /license/check` — Check the license now
- `DELETE /license/checkout` — Buy a license
- `POST   /license/checkout` — Buy a license
- `POST   /license/claim` — Ask for a license of your own
- `POST   /license/extend` — Ask for an extension
- `GET    /license/portal-link` — Link to the WPSD account
- `GET    /license/store` — Licenses for sale
- `PUT    /license/store` — Licenses for sale
- `GET    /license/terms` — Terms of Sale and Use: status
- `POST   /license/terms/agree` — Agree to the Terms of Sale and Use
- `GET    /license/terms/text` — Terms of Sale and Use: text
- `GET    /updates` — Updates
- `POST   /updates/check` — Check for updates
- `POST   /updates/clean` — Free up space
- `POST   /updates/install` — Install updates
- `POST   /updates/restart` — Restart for updates
- `PUT    /updates/settings` — Update settings
- `PUT    /updates/zone` — Update windows' time zone
- `GET    /wpsd-updates` — WPSD Palisade updates
- `POST   /wpsd-updates/action` — Install a WPSD Palisade release
- `POST   /wpsd-updates/check` — Check for a WPSD Palisade release
- `GET    /wpsd-updates/newest` — A channel's newest WPSD Palisade release
- `PUT    /wpsd-updates/settings` — WPSD Palisade update settings

## tag: airtest

- `GET    /airtest` — On-air test
- `POST   /airtest/skip` — Skip the on-air test
- `POST   /airtest/start` — Start the on-air test
- `POST   /airtest/stop` — Stop the on-air test

## tag: aprs

- `GET    /aprs/ssids` — APRS SSIDs in use
- `GET    /gps` — GPS for APRS positions
- `PUT    /gps` — GPS for APRS positions
- `POST   /gps/detect` — Find GPS receivers

## tag: auth

- `POST   /auth/adopt` — Adopt the device
- `GET    /auth/invite` — An invite
- `POST   /auth/invite` — An invite
- `POST   /auth/login` — Log in
- `POST   /auth/logout` — Log out
- `POST   /auth/password` — Change my password
- `POST   /auth/reset-code` — Reset the owner password with a reset code
- `GET    /auth/state` — Adoption and login state

## tag: backup

- `POST   /backup` — Download a backup
- `GET    /backup/auto` — Automatic backups
- `PUT    /backup/auto` — Automatic backups
- `DELETE /backup/auto/files/{name}` — Automatic backups: actions
- `GET    /backup/auto/files/{name}` — Automatic backups: actions
- `POST   /backup/auto/files/{name}/inspect` — Automatic backups: actions
- `POST   /backup/auto/key` — Automatic backups: actions
- `POST   /backup/auto/now` — Automatic backups: actions
- `POST   /backup/auto/passphrase` — Automatic backups: actions
- `POST   /backup/auto/probe` — Automatic backups: actions
- `POST   /pull/read` — Bring settings from another device
- `POST   /restore/inspect` — Restore a backup
- `GET    /restore/last` — Last restore
- `POST   /restore/reviewed` — Mark the last restore as reviewed in Guided Setup
- `POST   /restore/seen` — Mark the last restore's report as seen
- `POST   /restore/waiting` — Restore a backup waiting on the boot partition
- `POST   /restore/{id}` — Restore an inspected backup

## tag: calibration

- `GET    /calibration` — Modem calibration state
- `POST   /calibration/apply` — Save the calibration
- `POST   /calibration/auto` — Automatic calibration
- `POST   /calibration/clear` — Clear calibration measurements
- `POST   /calibration/start` — Start a modem calibration
- `POST   /calibration/stop` — Stop the modem calibration
- `GET    /calibration/stream` — Modem calibration stream
- `POST   /calibration/tune` — Tune the modem

## tag: cast

- `GET    /cast` — DVMega CAST
- `GET    /cast/firmware` — DVMega CAST firmware
- `POST   /cast/firmware/{target}` — Update a DVMega CAST's firmware
- `PUT    /cast/memories` — DVMega CAST memory list
- `POST   /cast/memories/use` — Use a DVMega CAST memory
- `PUT    /cast/presets/{mode}` — DVMega CAST presets
- `PUT    /cast/radio` — DVMega CAST radio mode
- `PUT    /cast/settings` — DVMega CAST settings
- `PUT    /cast/suffix` — DVMega CAST D-Star callsign suffix

## tag: config

- `GET    /bmcheck` — Another login on this device's BrandMeister ID
- `PUT    /bmcheck` — Another login on this device's BrandMeister ID
- `GET    /config/{service}` — Current config values
- `PATCH  /config/{service}` — Update config values
- `GET    /config/{service}/current` — Current config file
- `POST   /config/{service}/preview` — Preview config changes
- `POST   /config/{service}/revert/{id}` — Revert to a snapshot
- `GET    /config/{service}/snapshots` — Config snapshots
- `DELETE /config/{service}/snapshots/{id}` — Delete snapshots
- `GET    /modem/lights` — Modem status lights
- `PUT    /modem/lights` — Modem status lights
- `GET    /preferences` — Dashboard preferences
- `PATCH  /preferences` — Change dashboard preferences
- `GET    /radio/checks` — Radio settings that won't work on the air
- `POST   /radio/checks` — Radio settings that won't work on the air
- `POST   /radio/checks/fix` — Fix a radio setting that won't work on the air
- `GET    /radio/dialplan` — DMR Dial Plan
- `PUT    /radio/dialplan` — DMR Dial Plan
- `GET    /radio/dialplan/contacts.csv` — DMR contacts for a radio's codeplug
- `POST   /radio/dialplan/try` — Try a number on a DMR Dial Plan
- `GET    /radio/dstar/router` — Router help for D-Star
- `PUT    /radio/dstar/router` — Router help for D-Star
- `GET    /radio/freqclash` — Another station on this device's frequency
- `POST   /radio/freqclash/hold` — Hold transmit during a frequency clash
- `POST   /radio/freqclash/ok` — Say a frequency clash is on purpose
- `POST   /radio/freqclash/resume` — Transmit again during a frequency clash
- `GET    /radio/pocsag/filters` — DAPNET page filters
- `PUT    /radio/pocsag/filters` — DAPNET page filters
- `GET    /radio/relink` — Reflector Relink
- `PUT    /radio/relink` — Reflector Relink
- `DELETE /settings-view/hint` — The Basic view's one-time hint
- `GET    /settings-view/hint` — The Basic view's one-time hint
- `GET    /settings/shipped` — Shipped settings
- `GET    /snapshot-settings` — Snapshot settings
- `PUT    /snapshot-settings` — Set how many snapshots are kept
- `GET    /ysf/dgid` — YSF DG-ID routing
- `PUT    /ysf/dgid` — Set YSF DG-ID routing

## tag: core

- `GET    /status` — Application status

## tag: custom-settings

- `GET    /custom-settings` — Custom Settings
- `PUT    /custom-settings/off` — Switch every custom setting off, or back on
- `GET    /custom-settings/{service}` — One program's custom settings
- `PUT    /custom-settings/{service}` — Save a program's custom settings
- `POST   /custom-settings/{service}/check` — Check a custom setting
- `GET    /custom-settings/{service}/file` — A program's file as it is written
- `POST   /custom-settings/{service}/retry` — Try custom settings again

## tag: dashboard

- `GET    /dashboard/modes` — Modes & Networks state
- `GET    /dashboard/net` — The net this device is in
- `GET    /dashboard/setup` — Setup status
- `GET    /talk` — Talk
- `GET    /talk/call` — Talk: a call (WebSocket)
- `POST   /talk/operator` — Confirm the control operator (Talk)
- `GET    /voice/listen` — Listen to calls (owner)
- `GET    /voice/stream` — Now Heard's voice readings (SSE)

## tag: diagnostics

- `POST   /diagnostics/send` — Force a diagnostics send
- `GET    /diagnostics/settings` — Diagnostics settings
- `PUT    /diagnostics/settings` — Turn diagnostics on or off
- `GET    /diagnostics/status` — Diagnostics status

## tag: direct

- `GET    /direct` — find.wpsd.direct listing
- `PUT    /direct` — Turn the find.wpsd.direct listing on or off
- `GET    /direct/cert` — The wpsd.direct certificate

## tag: display

- `GET    /display/detected` — Displays found
- `GET    /display/nextion` — Nextion screen and screen files
- `POST   /display/nextion/check` — Check the Nextion screen
- `DELETE /display/nextion/files` — Remove one of your own screen files
- `POST   /display/nextion/files` — Add or remove a screen file
- `POST   /display/nextion/load` — Load a screen file into the Nextion
- `POST   /display/nextion/stop` — Stop loading a screen file
- `PUT    /display/oled-brightness` — OLED brightness
- `GET    /display/wpsd-screen` — WPSD screen
- `PUT    /display/wpsd-screen` — WPSD screen

## tag: dmrgateway

- `GET    /dmrgateway/custom-network/auto-rewrite` — DMR Custom network auto-rewrite
- `PUT    /dmrgateway/custom-network/auto-rewrite` — Turn the Custom network's auto-rewrite on or off
- `GET    /dmrgateway/custom-networks` — Custom DMR networks
- `POST   /dmrgateway/custom-networks` — Add a Custom DMR network
- `DELETE /dmrgateway/custom-networks/{id}` — Remove a Custom DMR network
- `PUT    /dmrgateway/custom-networks/{id}/digit` — A Custom DMR network's digit

## tag: firstopen

- `GET    /firstopen` — First open
- `POST   /firstopen/done` — First open seen

## tag: hostfiles

- `GET    /hostfiles/ids` — DMR and NXDN IDs for a callsign
- `GET    /hostfiles/names` — Who IDs and callsigns are
- `GET    /hostfiles/settings` — Hostfile updater settings
- `PUT    /hostfiles/settings` — Replace host file updater settings
- `GET    /hostfiles/status` — Hostfile updater status
- `POST   /hostfiles/update` — Force a hostfile update

## tag: hostlists

- `GET    /hostlists/{kind}` — Reflector/master list

## tag: hosts

- `GET    /hosts/custom` — Your own hosts and reflectors
- `POST   /hosts/custom` — Add one of your own hosts or reflectors
- `POST   /hosts/custom/check` — Check, change or delete one of your hosts
- `DELETE /hosts/custom/{mode}/{id}` — Delete one of your own hosts
- `PUT    /hosts/custom/{mode}/{id}` — Replace one of your own hosts

## tag: integrations

- `GET    /integrations` — Integrations
- `PUT    /integrations/activity` — Activity messages on or off
- `POST   /integrations/activity/places` — Add a place for activity messages
- `DELETE /integrations/activity/places/{id}` — One place for activity messages
- `PUT    /integrations/activity/places/{id}` — One place for activity messages
- `POST   /integrations/activity/places/{id}/test` — One place for activity messages
- `POST   /integrations/activity/test` — Try a place for activity messages
- `GET    /integrations/grafana` — Grafana dashboard
- `PUT    /integrations/heartbeat` — Heartbeat
- `POST   /integrations/heartbeat/test` — Try the heartbeat
- `PUT    /integrations/monitoring` — Monitoring on or off
- `POST   /integrations/monitoring/token` — A token for Prometheus
- `PUT    /integrations/mqtt` — Home Assistant and MQTT
- `POST   /integrations/mqtt/test` — Try the MQTT broker
- `GET    /system/metrics` — Readings for Prometheus

## tag: levels

- `GET    /levels` — Level setup state
- `POST   /levels/put-back` — Put back the last levels
- `POST   /levels/receive` — Set the receive polarity and level
- `POST   /levels/save` — Save the levels
- `POST   /levels/start` — Start Level setup
- `POST   /levels/stop` — Finish Level setup without saving
- `GET    /levels/stream` — Level setup stream
- `POST   /levels/touch` — Keep Level setup going
- `POST   /levels/transmit` — Set the transmit side
- `POST   /levels/tx/start` — Send a test signal
- `POST   /levels/tx/stop` — Stop the test signal

## tag: live

- `GET    /dashboard/live` — WPSD Live panel
- `GET    /live` — WPSD Live
- `PUT    /live` — WPSD Live
- `POST   /live/badge` — A new badge address
- `GET    /live/preview` — WPSD Live preview

## tag: logs

- `GET    /logs/counts` — Warnings and errors per log
- `GET    /logs/detail` — Recording detail
- `PUT    /logs/detail` — Set the recording detail
- `GET    /logs/download` — Download a log
- `GET    /logs/entries` — Log entries
- `POST   /logs/save` — Save logs now
- `GET    /logs/settings` — Log archive settings
- `PUT    /logs/settings` — Change log archive settings
- `GET    /logs/sources` — Log sources
- `GET    /logs/status` — Log archive status
- `GET    /logs/stream` — Follow a log live (SSE)

## tag: manage

- `GET    /manage` — Managers
- `POST   /manage/cw` — Send a message in CW
- `POST   /manage/dmr` — Switch a DMR network on or off
- `POST   /manage/mode` — Hold MMDVM-Host in a mode
- `POST   /manage/modes` — Pause or resume modes
- `POST   /manage/paging/dapnet` — Send a message through DAPNET
- `POST   /manage/paging/page` — Send a page over the air
- `PUT    /manage/paging/pagers` — Replace the saved pagers
- `GET    /manage/{id}` — One manager
- `POST   /manage/{id}/link` — Link or unlink a reflector
- `GET    /manage/{network}/batch` — A talkgroup batch's progress
- `GET    /manage/{network}/search` — Search talkgroups
- `POST   /manage/{network}/tg` — Change talkgroups
- `GET    /secrets` — API keys
- `DELETE /secrets/{network}` — Remove a network's API key
- `PUT    /secrets/{network}` — Save a network's API key

## tag: modem

- `GET    /firmware-update` — Modem firmware update
- `POST   /firmware-update` — Modem firmware update
- `POST   /firmware-update/cancel` — Continue or cancel a firmware update waiting for you
- `POST   /firmware-update/continue` — Continue or cancel a firmware update waiting for you
- `GET    /firmware-update/kept/{id}` — Download a kept modem firmware
- `POST   /firmware-update/put-back` — Put the previous modem firmware back
- `GET    /modem/board` — Modem identity
- `PUT    /modem/board` — Record the modem
- `GET    /modem/boards` — List the modems WPSD knows
- `POST   /modem/detect` — Detect attached MMDVM modems
- `GET    /modem/firmware` — Modem firmware
- `GET    /modem/info` — Modem details
- `GET    /modem/ports` — List candidate serial ports
- `GET    /modem/reset` — Can the modem be reset
- `POST   /modem/reset` — Reset the modem

## tag: mqtt

- `GET    /mqtt/activity` — Recent MQTT activity
- `GET    /mqtt/history` — Last-heard history
- `GET    /mqtt/history/export` — Call history as CSV
- `POST   /mqtt/history/purge` — Purge call history
- `GET    /mqtt/lastheard` — Last-heard activity feed
- `GET    /mqtt/latest` — Latest MQTT state
- `GET    /mqtt/links` — Gateway link status
- `GET    /mqtt/mode` — Current modem mode
- `GET    /mqtt/status` — Service lifecycle status
- `GET    /mqtt/stream` — Live MQTT event stream (SSE)

## tag: network

- `POST   /network/import` — Import a network profile
- `PUT    /network/order` — Saved Wi-Fi network order
- `GET    /network/region` — Wi-Fi country
- `PUT    /network/region` — Set the Wi-Fi country
- `GET    /network/saved` — Saved Wi-Fi networks
- `POST   /network/saved` — Save a Wi-Fi network
- `DELETE /network/saved/{uuid}` — One saved Wi-Fi network
- `POST   /network/saved/{uuid}/connect` — Switch to a saved Wi-Fi network
- `GET    /network/scan` — Scan for Wi-Fi networks
- `GET    /network/settings` — Wi-Fi setup settings
- `PUT    /network/settings` — Change Wi-Fi setup settings
- `GET    /network/signin` — Network sign-in
- `POST   /network/signin/check` — Check the network again
- `POST   /network/signin/open` — Open the network's sign-in page
- `GET    /network/status` — Wi-Fi status

## tag: people

- `GET    /people` — People
- `POST   /people` — People
- `DELETE /people/invites/{id}` — One person, an invite, or Who did what
- `GET    /people/log` — One person, an invite, or Who did what
- `DELETE /people/{login}` — One person, an invite, or Who did what
- `PUT    /people/{login}` — One person, an invite, or Who did what
- `POST   /people/{login}/signout` — One person, an invite, or Who did what

## tag: preferences

- `GET    /themes` — Dashboard themes
- `POST   /themes` — Dashboard themes
- `DELETE /themes/{id}` — Change or delete a theme made on this device
- `PUT    /themes/{id}` — Change or delete a theme made on this device

## tag: profiles

- `GET    /profiles` — Profiles
- `POST   /profiles` — Save what runs as a new profile
- `POST   /profiles/import` — Import a profile
- `POST   /profiles/keep` — Keep changes for now
- `GET    /profiles/schedule` — Profile schedule
- `POST   /profiles/schedule` — Profile schedule
- `POST   /profiles/schedule/fire` — Fire a cue now
- `POST   /profiles/schedule/fire/back` — Fire a cue now
- `POST   /profiles/schedule/missed/again` — A scheduled switch
- `POST   /profiles/schedule/missed/dismiss` — A scheduled switch
- `POST   /profiles/schedule/net` — Profile schedule: check in to a net every time
- `DELETE /profiles/schedule/{id}` — A scheduled switch
- `PUT    /profiles/schedule/{id}` — A scheduled switch
- `POST   /profiles/schedule/{id}/keep` — A scheduled switch
- `POST   /profiles/schedule/{id}/putback` — A scheduled switch
- `POST   /profiles/schedule/{id}/skip` — A scheduled switch
- `POST   /profiles/undo` — Undo changes not saved to the active profile
- `DELETE /profiles/{id}` — Delete a profile
- `PATCH  /profiles/{id}` — Rename a profile, change its note or rig
- `PUT    /profiles/{id}` — Update a profile from what runs
- `GET    /profiles/{id}/diff` — What a profile changes
- `POST   /profiles/{id}/duplicate` — Duplicate a profile
- `GET    /profiles/{id}/export` — Export a profile
- `POST   /profiles/{id}/switch` — Switch to a profile
- `GET    /rigs` — Rigs (calibrations)
- `POST   /rigs` — Add a rig
- `DELETE /rigs/{id}` — Delete a rig
- `PATCH  /rigs/{id}` — Rename a rig

## tag: radio

- `POST   /radio/restart` — Restart the radio

## tag: rfremote

- `GET    /rfremote` — RF Remote Control
- `PUT    /rfremote` — Save RF Remote Control settings
- `PUT    /rfremote/listen` — Transmitter listen-only
- `PUT    /rfremote/pin` — RF Remote Control PIN
- `POST   /rfremote/try` — RF Remote Control: try a call

## tag: rollcall

- `GET    /rollcall` — Roll Call: the nets
- `DELETE /rollcall/checkin` — Roll Call: leave the net
- `GET    /rollcall/checkin` — Roll Call: the net checked in to
- `POST   /rollcall/checkin` — Roll Call: check in to a net
- `PUT    /rollcall/favorites/{id}` — Roll Call: star a net
- `PUT    /rollcall/net-first` — Roll Call: nets first
- `GET    /rollcall/nets/{id}` — Roll Call: one net
- `DELETE /rollcall/reminders/{id}` — Roll Call: remind me of a net
- `PUT    /rollcall/reminders/{id}` — Roll Call: remind me of a net

## tag: security

- `GET    /security` — Security settings
- `PUT    /security/account-reset` — Allow a password reset from the WPSD account
- `POST   /security/password` — Change the owner password
- `PUT    /security/private-dashboard` — Make the live dashboard private
- `PUT    /security/recovery` — Set the recovery Wi-Fi passphrase
- `PUT    /security/ssh` — SSH on or off, password logins on or off
- `DELETE /security/ssh/keys` — Add or remove SSH keys
- `POST   /security/ssh/keys` — Add or remove SSH keys
- `GET    /security/tokens` — API tokens
- `POST   /security/tokens` — API tokens
- `DELETE /security/tokens/{id}` — Revoke an API token

## tag: services

- `GET    /services` — List all services
- `GET    /services/{id}` — Get service status
- `POST   /services/{id}/disable` — Disable a service
- `POST   /services/{id}/enable` — Enable a service
- `POST   /services/{id}/restart` — Restart a service
- `POST   /services/{id}/start` — Start a service
- `POST   /services/{id}/stop` — Stop a service

## tag: stats

- `GET    /stats` — Station stats
- `GET    /stats/export` — Station stats as CSV

## tag: support

- `POST   /support` — Send a message to WPSD support
- `POST   /support/answered` — Say what answered a question
- `GET    /support/answers` — Answers to match a support request against
- `GET    /support/summary` — The device summary
- `POST   /support/summary` — The device summary
- `GET    /support/tickets` — This device's support requests
- `GET    /support/tickets/{number}` — One support request
- `POST   /support/tickets/{number}/reply` — Answer a support request
- `GET    /testing` — Testing feedback on this device
- `GET    /testing/ask` — A request for this device's diagnostics
- `POST   /testing/ask/later` — Not now: hide the request until tomorrow
- `POST   /testing/ask/send` — Send the diagnostics file asked for
- `POST   /testing/feedback` — Send testing feedback
- `GET    /testing/reports/{id}` — One piece of testing feedback
- `POST   /testing/reports/{id}/reply` — Answer testing feedback

## tag: system

- `GET    /ambe/stick` — AMBE stick
- `POST   /ambe/stick/rescan` — Look for the AMBE stick again
- `POST   /ambe/stick/test` — Test the AMBE stick
- `GET    /display/nextion/buttons` — Nextion screen buttons
- `PUT    /display/nextion/buttons` — Nextion screen buttons
- `GET    /faults` — Faults standing now
- `GET    /geolocate` — Location by IP
- `GET    /outbound` — What this device sends
- `PUT    /outbound` — What this device sends
- `GET    /system` — Full system snapshot
- `GET    /system/clock` — The clock
- `GET    /system/cpu` — CPU information
- `GET    /system/details` — System details
- `GET    /system/discovery` — The device on the local network
- `PUT    /system/discovery` — The device on the local network
- `GET    /system/disk` — Disk information
- `GET    /system/host` — Host information
- `GET    /system/integrity` — Changed WPSD files
- `POST   /system/integrity/check` — Check WPSD's files now
- `POST   /system/integrity/notice` — The one-time notice was seen
- `GET    /system/integrity/repair` — Repair WPSD's files
- `POST   /system/integrity/repair` — Repair WPSD's files
- `GET    /system/licenses/{path}` — License text
- `GET    /system/memory` — Memory information
- `GET    /system/network` — Network information
- `GET    /system/open-source` — Open source
- `GET    /system/power` — Power and throttling
- `GET    /system/processes` — Processes
- `GET    /system/processes/settings` — Process monitor settings
- `PUT    /system/processes/settings` — Process monitor settings
- `GET    /system/temperature` — Temperature information

## tag: talkgroups

- `GET    /tgnames/listed` — A talkgroup's names in the host files
- `GET    /tgnames/mine` — Your own talkgroup names
- `PUT    /tgnames/mine` — Your own talkgroup names
- `GET    /tgnames/network` — Talkgroups on a DMR network
- `POST   /tgnames/parse` — Read a WPSD Classic talkgroup names file

## tag: watchdog

- `POST   /watchdog/reset/{service}` — Reset watchdog breaker
- `GET    /watchdog/settings` — Watchdog settings
- `PUT    /watchdog/settings` — Replace watchdog settings
- `GET    /watchdog/status` — Watchdog status
