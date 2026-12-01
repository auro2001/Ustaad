# UPS 3kVA Troubleshooting Guide (revision 2019)

## Alarms and overload

The UPS 3kVA signals faults with an audible alarm and front-panel indicators. Learn the patterns before you start work.

One beep every 4 seconds: the unit is running on battery because utility power is missing or out of range. This is normal during a power cut.

Continuous beeping with the battery fault indicator lit: battery fault. See the next section.

Continuous beeping with the load bar graph at full scale: overload. The connected load exceeds the rated 2,400 W. The UPS transfers to bypass after 30 seconds at 110 percent load and protects nothing in that state.

To clear an overload, reduce the connected load below 80 percent of the rating, which is 1,920 W. Move non-critical loads such as laser printers, space heaters and kettles off the UPS outlets, because their inrush current trips the overload alarm. Then press and hold the alarm silence button for 3 seconds to reset the indicator.

Two short beeps every 30 seconds: the internal temperature is high. Make sure the side vents have at least 10 cm of clearance and that the room is below 35 C. Clean dust from the vents with a soft brush and a vacuum. A blocked vent shortens battery life severely, because battery capacity halves for every 8 C above 25 C.

Always record the event log from the display menu before you clear any alarm. The log shows the last 20 events with timestamps and helps you separate a one-off event from a recurring fault.

## Battery faults and replacement

A battery fault alarm means the self test found low battery voltage, high internal resistance, or an open string. Before replacing anything, isolate the battery breaker, open the battery compartment and inspect the cells.

Check for swelling, cracked cases, electrolyte leakage and corroded terminals. A swollen cell is a safety hazard; handle it carefully and do not charge it.

Measure each 12 V cell with a multimeter after the unit has been idle for one hour. A healthy cell reads between 12.6 V and 13.2 V on float. Any cell that reads below 11 V has failed.

If one battery cell reads below 11 V, replace that single cell with a cell of the same rating and restore the string. Reconnect the battery breaker, run a self test from the front-panel menu, and confirm the battery fault indicator clears.

Tighten all terminals to 5 Nm. Loose terminals heat up under load and are a frequent cause of false battery faults on units installed in vibrating environments such as plant floors.

Dispose of lead-acid batteries through an authorized recycler. Record the date of battery installation on the label inside the compartment door. Expected battery life is 3 to 5 years at 25 C ambient. In hot rooms expect 18 months or less, and plan replacements before the monsoon season when power cuts are frequent.

## Transfer failures and self test

If the load drops during a power cut, the UPS did not transfer to battery. This is the most serious fault because it defeats the purpose of the unit.

First check the battery breaker on the rear panel. After battery work it is often left in the off position. With the breaker off the UPS shows normal operation on utility power but cannot supply the load from the battery.

Next run a self test from the menu: Settings, Test, Start. The test transfers the load to battery for 10 seconds. If the test fails immediately with the battery breaker on, measure the string voltage at the battery connector. For this model the string voltage should be about 72 V on float.

If the string voltage is correct but the transfer still fails, the transfer relay on the power board is suspect. Listen for the relay click at the start of the test. No click, or a click followed by a reset of the unit, indicates a failed transfer relay. Replace the transfer relay board (part UPS3K-TRB-02). Do not attempt to replace the relay component alone on the power board, because the board carries mains voltage and the repair voids the safety certification.

After any transfer repair, perform a pull-the-plug test with a non-critical load connected and confirm the load stays up for at least 2 minutes. Record the test result and the battery runtime estimate shown on the display.
