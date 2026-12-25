# SkyRC MC3000 · User guide · 2.0.0b5

[Back to the project](../README.md)

## Contents

1. [Getting started](#c01) · From setup to your first charge
1. [Charger](#c02) · Slots, programs, readings and finish times
1. [Batteries](#c03) · IDs, batches, health and history
1. [Battery types](#c04) · Prefixes, chemistry, limits and own programs
1. [Programs and rules](#c05) · Standard programs, program choice, time limits and internal resistance
1. [Reminders](#c06) · Due dates, outstanding reminders and repeat intervals
1. [Settings](#c07) · Chemistries, notifications, device settings, smart plug and export
1. [Dashboard card](#c08) · Setup, layout and automatic return
1. [Troubleshooting](#c09) · Connection, program selection, readings and notifications

<a name="kapitel-1"></a>
<a name="c01"></a>

## Getting started

From setup to your first charge

<a name="s054"></a>

### Charge safely

Insert rechargeable batteries only. Ordinary batteries can leak or burst when charged. Charge on a surface that cannot burn and stay nearby. Do not charge batteries with dents, rust, leaks or a damaged wrapper. If a battery gets unusually hot, smells or swells, cut the power as long as you can do so safely.

Before every start, check that the battery ID matches the label. With the wrong chemistry a battery can be overcharged and catch fire. Voltage alone cannot reliably tell chemistries apart.

The integration does not start deeply discharged lithium batteries. Below their minimum voltage they may be damaged inside and become dangerous when charged. If in doubt, take them to a battery collection point.

The integration checks limits and monitors the run over Bluetooth. If Home Assistant or the connection fails, only the charger’s own cut-off remains. If the card shows no connection, check the charger itself.

<a name="s002"></a>

### Connect the charger

Switch on the MC3000 and close the SkyRC app. The charger accepts only one Bluetooth connection at a time. In Home Assistant, go to Settings → Devices & services and confirm the discovered charger. If it does not appear, choose Add integration and search for SkyRC MC3000.

You need Home Assistant 2025.6 or later and a Bluetooth receiver within range. If you use an ESPHome proxy, it must support active connections. Open “SkyRC Charger” in the sidebar. If Home Assistant itself is set to German, the entry is called “SkyRC Ladegerät”.

The card and panel follow the language of your Home Assistant user account. Phone notifications, entries under Notifications and the name in the sidebar follow the system language. German, English, Spanish, French, Italian and Ukrainian are available, all other languages show English. This guide is available in German and English.

<a name="s003"></a>

### Several chargers or a new device

Support for several chargers is a beta feature. It has only been checked with simulated devices. Tell us on GitHub how it works for you.

Add another charger under Settings → Devices & services and give it a name. You can then switch between the devices at the top of the Charger and Settings tabs. The switch also shows where slots are running and where there is an error message.

Batteries, history, battery types, programs, rules, reminders and recipients apply to all chargers. Name, smart plug and device settings belong to the individual device. A battery that is already running in one charger cannot be started in another. This also applies while the first device is out of reach or disabled in Home Assistant, because it keeps charging on its own. Reconnect or enable it again so the integration can end the run. Delete its entry only if the device has failed for good. The battery is then free. Its data is kept, but the plug assignment and open messages of that device are lost. Messages name the charger in the title. With several devices, the Start and Stop actions require you to choose one.

If further entries were paused until now, they start after the update. Their batteries join the common list. If an ID exists twice, the entry you set up first counts. The integration sets the other battery aside and the Batteries tab points it out.

To replace a charger, end all active operations, select Reconfigure on its entry and enter the new MC3000’s Bluetooth address. Batteries and history are kept, even if you delete a charger.

<a name="s004"></a>

### Set up four batteries

Under “Settings → Battery chemistries”, enable the chemistry and save. Look for your model under “Battery types”. If it is missing, choose “Add type”, enter the manufacturer’s specifications and save.

For example, to label four AA cells, go to “Batteries → Add series”. Select type AA, set the count to 4 and the first number to 1. Check the preview, tap “Create” and label the cells AA01 through AA04.

![Add one battery or a batch](assets/anleitung-serie.en.svg)

<a name="s005"></a>

### Start your first charge

Under “Settings → Notifications”, select the phone that should receive completion and error alerts. Save your selection.

Insert AA01 and select its slot under “Charger”. Tap “Enter battery IDs”, choose AA and enter 01. Choose a program. Check the slot, battery ID and settings in the summary before tapping “Start”. Always supervise charging.

![Add the dashboard card](assets/anleitung-slots.en.svg)

<a name="s001"></a>

### Download diagnostics

Go to Settings → Devices & services, open the SkyRC MC3000 entry and choose Download diagnostics from its menu. Where available, the file includes firmware and hardware versions, connection status and the last reported signal strength in dBm with its time. While connected, the charger sends no signal to measure, so the value is from shortly before. The receiver (local or proxy) identifies where the last Bluetooth signal arrived. The connection itself may use a different route. UTC timestamps, disconnects and up to ten recent polling or charger errors cover the period since the integration last loaded. If a program does not start, the file also shows the last failed attempt with slot, battery chemistry, the program values sent, the charger’s confirmations and its readings before and after. The same details are included for the last successful start. The integration omits names, addresses, notes and battery IDs from its report. Review the entire file before sharing it.

<a name="kapitel-2"></a>
<a name="c02"></a>

## Charger

Slots, programs, readings and finish times

<a name="s006"></a>

### Select slots

Under “For”, select one or more idle slots containing batteries. “All” selects all available slots. The illustration shows slots 1 and 3 selected. These numbers indicate positions on the charger and are independent of battery IDs. On narrow screens such as a phone or wall display, slots without an active run show only number, voltage and state. Finished slots and slots with an error keep all details.

Tap an occupied slot in the overview to see its details. Use the separate controls under “For” to select slots for a new operation.

![Add the dashboard card](assets/anleitung-slots.en.svg)

<a name="s007"></a>

### Charge with or without a battery ID

“Enter battery IDs” takes you through the selected slots in order. Check each slot number, choose the prefix and confirm the digits on the battery label. On narrow screens the slot tiles shrink to a strip with number and voltage until you start or cancel. This leaves more room for the prefix and digits.

With “Charge without ID”, select the battery type. The integration cannot associate this operation with an individual battery, so it leaves it out of that battery’s history and test statistics. Finished runs without an ID are counted per program in the “Runs without ID” statistics under “Settings”. You can reset them there after confirming.

![Add a battery type](assets/anleitung-code.en.svg)

<a name="s008"></a>

### Why the card suggests a program

The card suggests a capacity test for a battery that has never been tested, is due for a test or has reached the configured charge count. When you select several slots, the card suggests a test only if all selected batteries meet one of these conditions.

Otherwise, the card prefers gentle charging (“Gentle charge”) where available. You choose the program for the group. Start slots separately to use different programs.

<a name="s009"></a>

### Programs and pre-start checks

Gentle, normal and fast charging (“Gentle charge”, “Normal charge” and “Fast charge”) use different current settings. A capacity test (“Capacity test”) charges, discharges and charges again. “Storage voltage” brings supported batteries to the configured storage voltage. The three charge programs and the capacity test are shown directly. “Storage voltage”, “Discharge”, “Cycle” and “Break-in” start out behind “•••”. Tap it to show them. Set the order and selection for each chemistry under “Programs & rules → Program choice”. A suggested program is highlighted.

Check every slot in the preview. “Will not start” gives the reason a slot will be skipped. “Start” may still be available for other slots. If the voltage looks wrong, check the ID, slot assignment and battery first. Voltage alone cannot identify the chemistry reliably.

<a name="s010"></a>

### Readings and charts

Depending on the current phase, slot details show voltage, current, charge added or removed, temperature, internal resistance and elapsed time. A missing reading does not mean zero. If readings are stale, the card waits for fresh data.

The chart plots voltage over time. Choose “Charge” or “Current” to switch the second scale between mAh and A. In the wide panel layout, the charts appear beside the slots.

![Readings and charts](assets/anleitung-curve.en.svg)

<a name="s011"></a>

### Estimated and latest finish times

For 4.2 V Li-ion cells, the integration estimates state of charge from voltage and accounts for the final charging phase. The estimated finish time (“est.”) can change during charging.

For a numbered NiMH battery, the card adds an estimate after a few minutes if at least three comparable curves for that battery type match the current voltage trend. This time only appears once the estimated remaining time is 30 minutes or less, because earlier estimates are often too early when the initial charge is unknown. Until then you only see the latest time. If the voltage trend is temporarily ambiguous, the estimate disappears and returns with the next match. The final recharge in a capacity test also counts as a comparison curve. During that final recharge, the integration uses the capacity it has just measured and shows the estimate after a few minutes, as long as three tests of the same battery type with a similar charge current exist. Once three of the battery’s own curves match, they carry more weight. At five, they take priority. Recent measurements count more.

If the results vary too much, the battery has no ID or a capacity test is still in its earlier phases, only the usual time is shown. For NiMH, the Home Assistant finish-time sensor continues to report the latest calculated time. The estimate has no effect on charger operation.

The starting charge of a NiMH cell is unknown. The latest time (“by”) is based on the capacity limit. A partially charged cell may finish much earlier. This calculation is independent of the safety timer.

<a name="s012"></a>

### Stop an operation and acknowledge alerts

If the details of a slot are open on your phone, close them first. In the card or the “Charger” tab, select the number of a running or paused slot to enter stop mode. Select more slots or tap “All”. If only running slots are available, you can select “All” directly. Tap “Stop” at the bottom, check the slot numbers and confirm. “Cancel” leaves the operations running. Check the slot status on the charger afterwards. If the charger cannot be reached, the integration keeps the stop and repeats it once the connection is back. Until then the slot shows “Stop pending”, and a message confirms the stop afterwards. The operation then counts as stopped, even if it finished in the meantime. The charge or test does not count in that case. This applies only to operations started in Home Assistant. Do not start anything on the charger itself in the meantime, the stop would end that too. If it is urgent, stop at the charger. In the start preview, “Cancel” only discards the planned action.

Error alerts stay on the card until you acknowledge them. Acknowledging an alert closes it. Check the cause before starting again. Error alerts also appear under Notifications in Home Assistant and as a phone notification. Acknowledging one place clears the others. Swiping away a phone notification acknowledges the alert only on Android, because the iPhone does not report it. Tapping “Turn off charger” in the notification acknowledges it on the iPhone too. Notifications sent through a group of notify services and notifications from versions before 2.0 are not removed when you acknowledge. Swiping away such an old notification does not acknowledge the alert, not even on Android.

Completion alerts appear under Notifications only if you add the “persistent_notification” service as a recipient in the panel under “Settings”. If you close their banner in the card or panel with “×”, the alert disappears there and on the phones too. If you delete it under Notifications or swipe it away on Android, the banner closes as well. If the banner goes away on its own, for example after a Home Assistant restart or when more than ten alerts are waiting, the alert stays on the phones. Under Notifications it stays until the next restart. Notifications sent through a group and from versions before 2.0 are not removed.

<a name="kapitel-3"></a>
<a name="c03"></a>

## Batteries

IDs, batches, health and history

<a name="s013"></a>

### Read a battery label

In EneAA07, EneAA is the prefix and 07 is the sequence number. If the prefix ends in a digit, the integration adds a hyphen. LaddaAA2450 and 7 become LaddaAA2450-07.

Copy the ID from the preview onto the label. This keeps the battery’s history identifiable even when you charge it in another slot.

![Add a battery type](assets/anleitung-code.en.svg)

<a name="s014"></a>

### Add one battery or a batch

For “Add battery”, choose the type and number. Check the suggested rated capacity and add an optional note.

For “Add series”, also enter the count. The first number is included, so four batteries starting at 7 get numbers 07 through 10. Numbers range from 01 to 99. Check that the numbers are free and tap “Create”.

![Add one battery or a batch](assets/anleitung-serie.en.svg)

<a name="s015"></a>

### Group, sort and delete batteries

When you first open “Batteries”, all types are expanded. Tap a type name to collapse or expand its group. “Open all” and “Close all” apply to all displayed groups. Home Assistant remembers your view and collapsed groups for your account.

Each type shows its battery count. From left to right the five counters indicate green (no concerns detected), yellow (limited use), orange (retest recommended), red (retire) and grey (insufficient data). The counts remain visible when you collapse a group.

Search and filters include collapsed groups. Matching groups open and their counters show only matches. While filtering, changes to expanded groups last until the filter changes. Clear all filters to restore your saved groups.

“Capacity suggestion” below the ID shows the proposed capacity for calculating currents. Open the battery to accept or decline. The rated capacity used to assess health stays the same.

Sorting applies within each type. Choose “Full list” to sort all batteries together or “Group by battery type” to group them again. Any suggested change appears just below the battery ID. History comes first, followed by the health assessment and settings. Both capacity fields are under “Settings”. Saving keeps your position and displays confirmation below the tabs. “Back” returns you to your previous position in the list.

“Sort by” offers eight sort options. The default is ascending battery ID. Tap the arrow beside the selector to reverse the order. Home Assistant remembers both settings for your account. On another device, reopen the tab to see your selection.

You can also sort by type, health, internal resistance, measured capacity, percentage of rated capacity, cycle count or last use. Ascending health order starts with retire, followed by retest, limited use and no concerns detected. Unrated batteries come last.

Measured capacity uses the last test only if it was a direct measurement. Percentage includes labelled estimates. Last use is the end of the last operation, including stops, errors and interruptions. If the end time is missing, the last known charge time applies. Missing values come last in both directions. Battery ID breaks ties.

“Select all visible batteries” selects visible rows only. Filtering and collapsing groups preserve existing selections. Check both lists before deleting. Hidden selected batteries also permanently lose all readings, test results and history. “Cancel” keeps the selection. “Clear selection” clears it.

If you switch tabs with unsaved changes, the panel asks first. The same applies to “← Back” in the battery details. “Stay here” keeps your input. “Cancel” below the fields discards it without asking.

<a name="s016"></a>

### Rated capacity and calculation capacity

Health always uses the manufacturer’s rated capacity. Calculation capacity determines currents derived from C-rates. If the last test result falls below 90% of calculation capacity, the battery details suggest an adjustment.

For a calculation capacity of 2,000 mAh, the threshold is 1,800 mAh. A test result of 1,740 mAh gives a rounded suggestion of 1,750 mAh. Exactly 1,800 mAh produces no suggestion.

Choose “Adjust”, check the preview and save. “No” immediately records your decision for this battery and test, leaving both capacities unchanged. A new test may trigger another suggestion. The battery type’s programs then use the new capacity.

After a connection loss, the panel checks the battery details again. If two devices changed the same field differently, saving is blocked. Copy your entries, reopen the battery and check the current values.

<a name="s017"></a>

### Health ratings and weak batteries

Open “Explain symbols and status” under “Batteries”. The bar compares capacity with the rated value. Teal means no warning rule was triggered. Orange means weak. “Slot” indicates an active operation and “now” means care is due. IR is internal resistance in milliohms (mΩ). “chg.” means charges.

“Capacity suggestion” appears below the ID when the last test measured less than 90% of calculation capacity. At 2,693 mAh out of a rated 3,000 mAh, the details show 89.8%. Changing calculation capacity to 2,700 mAh leaves that figure at 89.8%. The warning threshold uses the nearest whole percentage, here 90%.

“ok” only means that no warning rule was triggered. A battery with good capacity can still have high internal resistance. Its voltage may drop under load or the battery may heat up. Check the contacts, temperature and state of charge. A single outlier alone does not justify retiring a battery.

Open the battery for an assessment. Grey means there is insufficient data or only an estimate. Green means a direct test and a usable IR comparison showed no concerns. Neither rating guarantees safety. RAM cells have no capacity test.

Orange recommends a retest, for example after one low test, a low estimate or an unusual IR reading. Yellow means limited use. Two consecutive comparable discharge tests fell below the limit. Expect shorter runtime. If the IR comparison is missing, check performance under load first.

Red recommends retirement. In addition to two low tests, an IR warning rule must be triggered with at least two abnormal readings. Remove the battery from regular use and take it to a battery collection point. The integration never deletes batteries automatically.

Do not use, charge or test a battery that is damaged, swollen, leaking or unusually hot. Contact the collection point before transporting it. Never put batteries in household waste.

New tests record currents, voltage limits, rest periods and the first available temperature during discharge. Compare tests at similar temperatures. Charge, discharge and termination currents may each differ by up to 10% of the higher value. Different program types, voltage limits, rest periods, temperature limits or time and capacity cutoff rules prevent two tests from confirming a decline together. For older readings with incomplete information, the integration assumes the same program. Estimates never count as confirmation.

![Health ratings and weak batteries](assets/anleitung-health.en.svg)

<a name="s018"></a>

### History, cycles and energy

The overview shows the cycle count and next due date. Open a battery and tap a point in the history chart. Use the arrows to move between readings. The two buttons show or hide each series separately. A charge counts as a cycle if it adds at least 20% of rated capacity. For cycles, break-in and capacity tests, each charge after a discharge counts. Discharging does not count, not even to storage voltage. The same 20% limit applies to the capacity test due date.

The left axis shows capacity in mAh. The dashed line marks rated capacity. Estimated results are labelled. Orange circles show internal resistance in mΩ on the right axis. The first median appears after three valid readings for the same battery. Each median is the middle value of the last three readings.

The date marks the end of a successful operation. Older resistance readings without reliable dates still contribute to health assessments. If dates are missing, another chart shows all resistance readings in measurement order. Lines indicate references and thresholds. Select a capacity reading to see its test conditions.

“Last finished run” shows the most recent result for this battery. Any subsequent completion, stop, interruption or error replaces it. Capacity history remains intact. “shared” means other slots were active at the same time. The smart plug measures the whole charger. Adding these readings as separate energy totals would count some consumption more than once.

<a name="kapitel-4"></a>
<a name="c04"></a>

## Battery types

Prefixes, chemistry, limits and own programs

<a name="s019"></a>

### Add a battery type

Choose “Add type”. Enter a descriptive name and a unique prefix of up to twelve letters or digits. A mixed prefix must begin with a letter. Digits alone are allowed. Spaces, accented letters and special characters are not allowed. If the prefix does not fit, the reason is shown right below the field.

Choose the corresponding chemistry. Use “NiMH (Eneloop type)” for Eneloop and LADDA, and “NiMH” for conventional NiMH cells. If an option is missing, check which chemistries are enabled.

![Add a battery type](assets/anleitung-code.en.svg)

<a name="s020"></a>

### Capacity, maximum charge current and discharge cutoff

Capacity in mAh is the initial value for new batteries. Maximum charge current in mA limits all charging speeds. Enter the manufacturer’s specification. The charger also enforces a 3,000 mA limit.

“Test end (mV)” sets the discharge cutoff voltage for capacity tests. Leave it empty to use the chemistry default. Check the units carefully. 1.00 V equals 1,000 mV.

<a name="s021"></a>

### Edit a type already in use

The “Batteries” column shows how many batteries use the type. While any battery uses it, you can change its name, but the prefix, chemistry and delete option are locked.

Review changes to the current limit and discharge cutoff before the next start. “Discard” discards unsaved edits.

<a name="s052"></a>

### Programs of a battery type

In the list of battery types, tap “Programs”. For each function choose “Standard program”, “Custom program” or, once there is an own program, “Don’t offer”.

An own program starts with the values of the standard program. Give it a name and enter the values from the data sheet. Currents are C-rates. Next to them the panel shows the mA for the type’s capacity. For lithium batteries, an own program sends the entered termination current to the charger exactly as entered, but no more than half the charge current. It is prefilled with what the standard program would send at the type’s capacity.

As soon as a type has an own program, it offers only its own programs and the adopted standard programs. The panel lists the programs that drop out and offers “Adopt remaining standard programs”. If batteries already use the type, it asks before saving. Without a capacity test, these batteries get no test suggestion and no test reminder.

“Use as template for” uses a program as the starting point for another function. “Copy to battery type” copies it to another type of the same chemistry. If something is already set there, the panel asks first.

Every battery of the type gets these programs. The integration converts the currents using each battery’s capacity. In the battery details, “Programs for this battery” shows the values sent at start. The type’s maximum charge current and discharge cutoff remain the upper and lower limits. Without a battery ID, the chemistry’s standard programs always apply. If break-in is missing, the programs section gives the reason.

<a name="kapitel-5"></a>
<a name="c05"></a>

## Programs and rules

Standard programs, program choice, time limits and internal resistance

<a name="s022"></a>

### Which setting takes precedence?

Under “Programs & rules”, open the battery chemistry. This is where the standard programs are. Saving changes them for every battery without its own program. Own programs of a battery type stay unchanged.

The discharge cutoff of a battery type is a fixed limit. No program discharges a battery of that type any deeper.

Up to version 1.5 you could set fixed values for each battery. They are no longer used. After the update, Home Assistant reports once how many batteries are affected. The values are listed under “Battery types → Former values per battery” until you delete the list. The notice in Home Assistant then disappears too. Installing version 1.5 again afterwards loses this list and your own programs. The only way back is the Home Assistant backup from before the update.

<a name="s023"></a>

### Calculate current from the C-rate

Multiply calculation capacity in mAh by the C-rate. The integration rounds to the nearest 50 mA, with a minimum of 50 mA and a maximum set by the lower of the type and device limits. The charger allows up to 3,000 mA for charging and 2,000 mA for discharging.

For a 2,000 mAh NiMH cell, the defaults of 0.5 C, 0.75 C and 1 C give 1,000, 1,500 and 2,000 mA. With a type limit of 1,500 mA, normal and fast charging use the same current.

The defaults for 4.2 V Li-ion are 0.3 C, 0.5 C and 1 C. If the values differ from what you expect, check the selected chemistry and the battery type’s own programs first.

![Calculate current from the C-rate](assets/anleitung-rates.en.svg)

<a name="s024"></a>

### Voltage and charge termination

“Charge end voltage” and “Discharge end voltage” set the charge and discharge cutoff voltages for the selected chemistry. The default voltage drop ΔV for NiMH is 0 mV. The default discharge cutoff for a test is 3,000 mV for 4.2 V Li-ion and 1,000 mV for NiMH.

For 4.2 V Li-ion, the integration uses the higher of the configured minimum and one tenth of the charge current for termination, capped at half the charge current. With a charge current of 1,500 mA and a minimum of 100 mA, the termination current is 150 mA.

“Storage voltage” has its own target voltage. The default for 4.2 V Li-ion is 3,800 mV. Only supported chemistries offer this program.

“Minimum battery voltage to start” is available for NiZn only. No program starts if a battery is below it. The default is 1,100 mV, with a range of 500 to 1,500 mV. Follow the data sheet of your batteries.

<a name="s025"></a>

### Capacity tests and rest periods

The MC3000 charges, discharges and charges again. The discharge phase provides the measured capacity. The integration uses Refresh for NiMH and a single Cycle for Li-ion. The test rule determines discharge current. At 2,000 mAh and 0.2 C, this is 400 mA.

The charging phases use the gentle current; an own program can change it. The charger pauses after the first charge and again after discharge. A 60-minute rest setting adds two hours in total.

![Capacity tests and rest periods](assets/anleitung-test.en.svg)

<a name="s026"></a>

### Temperature and capacity limits

Under “General”, set the temperature cutoff between 20 and 50 °C. The default is 45 °C. The capacity cutoff equals calculation capacity multiplied by a factor from 1.0 to 1.5. At the default factor of 1.2, a 2,000 mAh cell has a cutoff of 2,400 mAh.

These values are cutoff limits. The health rating still compares the test result with rated capacity.

<a name="s027"></a>

### Safety timer and the 24-hour limit

For a charge, the integration divides capacity in mAh by current in mA and multiplies by 60 to get minutes. A test includes two charges, one discharge and both rest periods. Storage mode uses the longer of the charge and discharge times.

The integration multiplies the expected duration by the time factor, adds 30 minutes and rounds up to a whole minute. With 2,000 mAh, 1,000 mA and a factor of 1.5, a 120-minute charge gets a 210-minute limit.

The factor ranges from 1.1 to 3.0. If the result exceeds 1,440 minutes, capacity tests and cycles run without a time cutoff, as the charger manual recommends for long cycling. Break-in always runs without a time cutoff. Other programs have a maximum of 1,440 minutes. Temperature and capacity cutoffs remain active.

<a name="s051"></a>

### Discharge, cycle and break-in

“Discharge” discharges once at the test current down to the battery type’s discharge cutoff, or the chemistry’s cutoff if the type has none. The battery is empty afterwards. This does not count as a charge. Recharge lithium batteries soon, at least to storage voltage. Stored empty, they can discharge too deeply and suffer permanent damage.

“Cycle” alternates charging and discharging. Under “Programs & rules → Cycle and break-in”, choose the sequence and a cycle count from 1 to 99. The default is charge > discharge > charge with 3 cycles. The charger continues the pattern alternately, so 3 cycles make seven steps. Charging uses the gentle current, discharging the test current. The capacity test rest period applies between steps. For an Eneloop AA this takes about 30 hours.

“Break-in” is available for NiMH and NiCd from 500 mAh rated capacity, if the battery type’s maximum charge current allows at least 0.1 C. It follows IEC 61951: discharge at 0.2 C to 1.0 V, charge at 0.1 C for 16 hours, rest for one hour, then discharge at 0.2 C again. The integration calculates the currents from rated capacity and does not let you change them. In an own program of the battery type, you can set the discharge cutoff between 0.9 and 1.1 V. 1.0 V matches the standard. The procedure takes 28 hours or more and leaves the battery empty. Alternatively, choose charge > discharge > charge as a forming charge, which ends full and takes 39 hours or more.

Both programs also count as a capacity test. The result is the last discharge that followed a charge in the same run and was recorded in full. If Home Assistant misses the end of a discharge, that discharge does not count. If no reliable reading remains, the completion message says so. With discharge > charge > discharge, the second discharge counts. The battery details show “Cycle” or “Break-in” after the reading. A test and a cycle do not confirm each other in the assessment because the programs differ. Runs from older versions are not counted retroactively. The curves of cycles and break-in are not kept permanently.

<a name="s053"></a>

### Set up the program choice

Each chemistry under “Programs & rules” has a “Program choice” section. Use ↑ and ↓ to set the order in the card and panel. Without a tick at “show directly”, a program sits behind “•••” and stays selectable. At least one stays visible.

A suggested program keeps its place and is highlighted. If it is behind “•••”, it ends the visible row. An own program takes the place of its function.

<a name="s028"></a>

### When is a battery flagged as weak?

One triggered rule is enough. For capacity, the integration compares the rounded health percentage with the chemistry threshold. Defaults are 75% for NiMH and 80% for 4.2 V Li-ion. A value exactly at the threshold does not trigger this warning.

An individual IR trend requires at least six valid readings. The integration compares the rounded medians of the first and last three readings. With an initial value of 40 mΩ and a permitted rise of 50%, only a value above 60 mΩ triggers the warning.

<a name="s029"></a>

### Comparison with other batteries of the same type

The comparison requires readings from at least three other batteries. Each contributes the median of up to three recent valid readings. The integration takes the median of those values.

For 36, 40 and 48 mΩ, the type median is 40 mΩ. A 50% margin puts the threshold at 60 mΩ. Of 58, 61 and 64 mΩ, two exceed that limit. This meets the default rule of two out of the last three. You can require one to three readings above the limit.

<a name="kapitel-6"></a>
<a name="c06"></a>

## Reminders

Due dates, outstanding reminders and repeat intervals

<a name="s030"></a>

### When is a test due?

Go to “Settings → Notifications” and expand the chemistry under “Care schedule”. For Eneloop, a test is due after 20 charges or 365 days, whichever comes first. Conventional NiMH and NiCd use 10 charges or 365 days. Only charges of at least 20% of rated capacity count. The default is 365 days for NiZn, Li-ion, LiHV, LiFePO₄ and Na-ion, and 730 days for LTO. RAM cells have no capacity test.

The interval starts at the last test or when you added the battery. If both limits are reached, you get a single test reminder. Set the interval to 30–1,825 days or, where available for nickel cells, 1–100 charges. Set an interval to 0 to disable it.

“Fill in defaults” restores the defaults for one chemistry. Save afterwards. Reminders never start a program.

![When is a test due?](assets/anleitung-due.en.svg)

<a name="s031"></a>

### Other battery care reminders

The storage check interval starts at the last successful charge or when you added the battery. Defaults are 90 days for NiZn and LiHV, 180 days for Li-ion, LiFePO₄, Na-ion and RAM, and 365 days for LTO. Choose 7–730 days or 0 to disable the check. Follow the manufacturer’s data sheet. Elapsed time alone cannot tell you the state of charge.

When you update, custom intervals that differed from the previous defaults are kept. Previous defaults are replaced by the new values for each chemistry. Review your settings if you deliberately chose 10 charges, 180 days or 365 days.

“Reminders” also lists batteries with warnings. “Open” opens the battery details. Reminders for active slots pause until the operation ends. The “Runs without ID” statistics under “Settings” show how many runs without battery ID finished, per program and since the last reset. Aborts and errors are not counted.

<a name="s032"></a>

### When does a reminder disappear?

The list uses saved measurements. A new test restarts the test interval and a new charge restarts the charge interval. A weak battery warning (“Weak”) remains while any warning rule applies. Opening the battery does not clear a due reminder.

Outstanding reminders repeat after seven days. The notification lists up to eight items. For larger batches, it shows counts by reason and the number of affected batteries. One battery may have several reminders. Open “Reminders” for the complete list.

In a Companion App notification, “Remind me tomorrow” and “Pause for 7 days” apply to all recipients, including newly due care reminders. On an iPhone, press and hold the notification to see the buttons. Other notification services may lack these actions.

Under “Reminders”, start the shared pause, extend it by another seven days or end it. At the next scheduled check, only outstanding items are sent. Completion and error alerts remain immediate. If Home Assistant is off at the scheduled time, it checks again at the next regular time.

Below an individual reminder, “Remind me tomorrow” and “Remind me in 7 days” postpone only that item. A shared pause takes precedence. A later individual reminder date is preserved.

“Delete” removes a single notice until its cause arises again. For storage and capacity test reminders, the interval restarts today as if checked. A weak battery reappears only when its rating changes. Once every notice of a care message is deleted or resolved, for example because the battery was tested, charged or removed, the message disappears on the phones and under Notifications usually within a minute. If you delete only the message there, the notices stay open in the “Reminders” tab.

<a name="kapitel-7"></a>
<a name="c07"></a>

## Settings

Chemistries, notifications, device settings, smart plug and export

<a name="s033"></a>

### Show or hide battery chemistries

Select the chemistries you use and save. This controls the visible rules, program choices and options for creating batteries and types.

Existing batteries stay on the list if you disable their chemistry. Enable it again before starting an operation. Hiding a chemistry preserves its rules.

If the measured voltage fits several enabled chemistries, the card warns before the start. For batteries with an ID you can turn this warning off here. Do so only if you always compare label and ID, because a battery can be overcharged with the wrong chemistry. When charging without an ID, the warning always appears.

<a name="s034"></a>

### Notifications and where they open

Choose recipients for completion and error alerts separately from those for battery care. If a phone is missing, check that the Home Assistant app is signed in and its notification service is available.

Tap “Send test message” below the relevant list. The test goes to the currently selected recipients, even before you save. Tapping the message opens the last saved destination. “Request accepted” confirms that the service accepted the request. Check the phone for delivery. Testing works during a care pause and leaves the schedule unchanged.

Under “Open on tap”, choose the panel or a dashboard. The default panel path is /mc3000. Under “Care schedule”, the default is 19:00 in the Home Assistant time zone. Change the time if needed and save. If nothing is due, no reminder is sent.

<a name="s035"></a>

### Device settings and resets

Open Device settings to read the values from the MC3000. Firmware and hardware versions are read-only. You can change the temperature display, system beep, display mode, screensaver, fan control and input voltage.

Display and fan options use the device’s numeric codes. Check what each code means on your MC3000 before making changes. Firmware 1.27 documents display values of 0–5, fan values of 0–9 and an input voltage range of 10,000–13,000 mV. These ranges describe accepted inputs and do not recommend any particular setting.

Wait until all four slots are idle. This also applies to the beep switch in Home Assistant. Choose Save to device to send all changes together. The integration reads the settings back to verify them. If someone has changed a setting on the charger, review the current values and make your selections again.

Read from device discards unsaved device edits. If the result is unclear, check the settings on the charger first.

Under Reset, you can restore factory settings or reset calibration data. A factory reset may erase custom charger programs. Resetting calibration can affect measurement accuracy. Your battery records in Home Assistant remain intact.

Wait until all slots are idle. Read the consequences and choose “I understand. Continue”. Within two minutes, enter the displayed word and confirm the selected reset a second time. Cancelling, closing the dialog or changing languages ends the process. Verify the result on the charger. If the response is unclear, do not repeat the command on a guess.

<a name="s036"></a>

### Assign a smart plug

Find the switch by name, device, area or entity ID. Power and energy sensors are optional. If exactly one sensor matches a measurement, the integration can select it for you. Check the assignments and save.

Use the charger card to switch the plug and view readings. Power in watts is the instantaneous consumption. Battery details show the energy used during the last completed operation if the plug measured it.

“Stop” ends only the selected slots. The red “E-STOP” button on the card and the “Charger” tab affects all four slots. Home Assistant sends the power-off command only after you select “Turn off now” on the opposite edge of the screen. It does so immediately, without waiting for Bluetooth or for results to be saved.

When the plug reports that it is off, active operations are recorded as interrupted. The button reads “E-STOP LOCKED”. The integration blocks power-on even after a restart. Tap the button and confirm “Unlock” to unlock. The plug stays off until you switch it on again.

If there is no response, the charger may still be running. Check the power supply in person. “RETRY OFF” lets you confirm another power-off attempt. The lock applies only within this integration. Other controls and automations can still switch the plug on.

The display reflects the switch state in Home Assistant. It cannot prove that power has been disconnected. Power-off can fail if Home Assistant, the network or the plug fails. This feature cannot replace a certified emergency stop.

Under “Settings → Smart plug” you can hide the “E-STOP” button. This applies to the card and the “Charger” tab together. You can still switch off with “Turn off” at the top of the card, which asks first while a slot is running and waits until results are saved. The emergency stop does not wait. While hidden, the button appears nowhere until you show it again. If the plug reports no state, “Turn off” is missing too. In that case, disconnect the power on site. If the emergency stop is engaged when you hide the button, switching on stays locked. Show the button again to unlock.

With several chargers, each one needs a plug of its own. A shared plug cannot be assigned because switching off after one run would also affect the other device.

![Assign a smart plug](assets/anleitung-plug.en.svg)

<a name="s037"></a>

### Automatic power-off and keeping the charger on

Enable automatic power-off and choose a delay. The default is two minutes. Power-off requires all slots to have finished and their data to have been saved. This also applies after an error.

The card shows the scheduled power-off time. Tap “Keep on” to cancel it. The charger stays on if a slot is still running or saving failed.

After an error or connection loss, the app may offer “Turn off charger”. This button requires a direct Companion App notification service and is unavailable for groups. Check all slots before switching off.

<a name="s038"></a>

### Download measurements as JSON

Under “Measurement data”, choose “Download measurement data (JSON)”. Each battery retains up to ten charge curves and five test curves. Each new curve contains up to 150 readings. When a limit is reached, the next curve replaces the oldest of the same kind.

The file includes curves, capacity tests and internal resistance readings. Older measurements may lack dates. Use a Home Assistant backup for a complete copy of your battery data.

During migration, the integration makes a one-time backup of the previous data, including older operations. That backup remains even if you later delete batteries. Restoring it will lose measurements recorded since the backup.

From version 2.0, batteries, history and common settings are kept in one common storage. They remain even if you remove the charger from Home Assistant, and are back when you set it up again. Remove it and set it up with version 2.0 or newer for this to work. The smart plug and automatic switch-off belong to the charger, so set them again afterwards. To start from scratch, delete the batteries in the panel.

Create a backup before updating to 2.0. In Home Assistant, go to “Settings → System → Backups”. The files of the previous version stay unchanged during the move. If you go back to a version before 2.0, you see the data from the day of the move, without later charges and tests. Only switch while no slot is running. If you change batteries, types or settings in the old version, or it finishes an operation, its data applies when you update again. Charges and tests recorded with 2.0 are then missing. If several chargers shared the battery list, the data from 2.0 always applies. If Home Assistant reports that the battery data is damaged or missing, restore a backup.

<a name="kapitel-8"></a>
<a name="c08"></a>

## Dashboard card

Setup, layout and automatic return

<a name="s039"></a>

### Add the dashboard card

Edit your dashboard and choose Add card → SkyRC MC3000. Select the charger, enter the title and save the card.

Control the slots directly from the card. Open the sidebar panel for the battery list, rules and settings. In narrow layouts, open a slot to see its chart.

With several chargers, choose the right one under Charger in the card editor. Without a choice, the card shows the one that was set up first. You can add a card for each device. If you delete that device and set it up again, it moves to the end. Then choose it in the card.

![Add the dashboard card](assets/anleitung-slots.en.svg)

<a name="s040"></a>

### Return to the overview after inactivity

In the card editor, enter the number of seconds without interaction before the overview returns. Choose 0 to disable it or set up to 600 seconds in five-second increments.

For a wall display, try 15 seconds. Only the view changes. Active programs keep running.

<a name="kapitel-9"></a>
<a name="c09"></a>

## Troubleshooting

Connection, program selection, readings and notifications

<a name="s041"></a>

### Why won’t the MC3000 connect?

Close the SkyRC app on all devices. The charger accepts only one Bluetooth connection. Check power, range and Bluetooth availability in Home Assistant. A Bluetooth proxy must support active connections. A receive-only proxy cannot connect to the charger.

<a name="s042"></a>

### Why can’t I select a slot?

Check that the charger detects the battery and the slot is idle. If you see “No idle slot with a battery”, check whether a program is still running. Entering IDs requires a connection and at least one selected slot.

<a name="s043"></a>

### Why isn’t the battery ID recognised?

Look up the battery in the list. Check the prefix, hyphen and sequence number. Creating a type alone does not create individual batteries. Also check that the corresponding chemistry is enabled.

If the “Batteries” tab lists unreadable batteries, their stored data is damaged or their battery type is missing. The data is kept. If only the type is missing, add it again with the same prefix and chemistry and restart Home Assistant. The batteries then return. With a different chemistry, they stay set aside for safety. If the former chemistry is known, the tab names it. If it can no longer be read, the batteries do not return and you have to add them again. Do not create the batteries themselves again first, otherwise the old data stays set aside. The tab then tells you so. If you delete the new battery and restart Home Assistant, the old one returns.

<a name="s044"></a>

### Why is a program missing or Start unavailable?

Select one slot first. When several batteries are selected, the card shows only the programs they share. Check the enabled chemistry and read the reason in the start preview. If the voltage still looks wrong, cancel and check the slot assignment on the charger.

<a name="s045"></a>

### Why is a test suggested?

Open the battery and check for a previous test. Compare the last test date and, for NiMH, the number of charges since that test with your reminder settings. A suggestion never starts a program automatically.

<a name="s046"></a>

### Why does the current differ?

Check the battery type’s program, calculation capacity, C-rate and type limit in that order. Allow for rounding to 50 mA and the charger’s limit. Compare the start preview with your intended setting. Instantaneous current can vary with the phase.

<a name="s047"></a>

### Why is a battery flagged as weak despite good capacity?

Open the battery and read the reason above the input fields. An increase over its early readings or repeatedly high values compared with other batteries of the same type can trigger a warning. Check both thresholds under “Internal resistance”.

<a name="s048"></a>

### Why is the remaining time or history missing?

Check the connection and slot status. A forecast needs fresh readings and information about the active program. Reopen the slot when new data arrives. An operation needs a battery ID to appear in that battery’s history.

If a single slot with an operation started in Home Assistant does not answer for two minutes, an error alert appears. Its readings are then out of date. Check the slot on the charger.

<a name="s049"></a>

### Why haven’t I received a notification?

After the start, the card says that you will get a notification only if a recipient is set up. Check the recipients for that notification type. Open the Companion App and check notification permissions on your phone. The seven-day repeat interval also applies to outstanding care reminders.

<a name="s050"></a>

### Why is the smart plug still on?

Check the switch assignment, automatic power-off setting and delay. Check all slots and look for errors saving the results. Choosing “Keep on” cancels the scheduled power-off.
