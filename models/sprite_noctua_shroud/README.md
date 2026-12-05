# sprite_noctua_shroud — print and fit

**Print:** PETG, 0.4 mm nozzle, **0.2 mm layers** (the floors under the two screw heads are
3 layers), 3 perimeters, 20 % infill, no supports. Two parts: `duct` (fan face down) and
`intake` (rim down), each already oriented in the exported files.

**Fit:**
1. Remove the stock 30 mm blower and its elbow on the left side of the head.
2. Fit the Noctua to the duct first, label side towards the duct (it blows into the
   duct): the 4 self-tapping screws that come with the fan go in from the hot-end side
   of the duct, through the countersunk free holes in the thin plate, and cut their
   thread in the fan only.
3. Undo the screw at the top front corner of the motor and the front screw of the metal
   part-cooling plate (right side of the head, both at the front).
4. Hold the duct against the heatsink end, drop the two stock screws down the tubes and
   start the **lower** one first (round hole: it locates the duct). Then slide the top
   screw along its slot until it finds the motor's hole, and tighten both with a long
   2.5 mm hex key. Do not overtighten: there is only 0.6 mm of plastic under each head.
5. Wiring: the fan's NA-AC9 2-pin adaptor (or a splice) onto the stock heatsink-fan plug,
   red = +24 V; PWM and tacho unconnected. Check polarity with a meter first.
6. Push the intake over the fan from the right, cable through the notch in its top
   wall. Fit it after the two mounting screws are tight (it is in the way of the hex key
   for the last millimetre of the top slot).
7. Before homing, move the head by hand to maximum X and check the fan clears the frame.
