// License: GPL-3.0
// Removable NFC tag holder for filament spools in an Anycubic ACE Pro.
//
// A springy open ring sits in the spool's hub hole; a flat arm carries a round
// sticker against the side of the spool. Pinch the two ears to take it out.
// Nothing touches the rim: the ACE turns spools on rollers there.
//
// z = 0 is the outside face and the print bed. The ring points into the hub.

/* [Your spool] */
// Smallest and largest hub hole this copy should fit (mm)
bore_min = 53;
bore_max = 56;
// Spool centre to tag centre (mm). NOT MEASURED on an ACE: see README.
tag_radius = 62;

/* [Tag] */
tag_d = 25;
tag_clearance = 0.6;   // on the diameter
pocket_depth = 0.8;

/* [Strength] */
skin = 0.8;            // plastic over the tag; face thickness = skin + pocket_depth
ring_wall = 3;
ring_depth = 12;       // how far it reaches into the hub
preload = 1.5;         // ring is this much larger than bore_max when relaxed

/* [Hidden] */
$fn = 160;
face_t = skin + pocket_depth;
ring_r = (bore_max + preload) / 2;
lip = 3;
ear = 10;
ear_t = 3;
arm_w = 16;
tag_rim = 2;
lead_in = 1.5;
// Relaxed gap must swallow the lost circumference at bore_min, plus some air.
gap = PI * (bore_max + preload - bore_min) + 4;
half_gap = asin((gap / 2 + ear_t) / ring_r);

assert(bore_max > bore_min, "bore_max must exceed bore_min");
assert(bore_max - bore_min <= 4, "a ring this stiff covers at most 4 mm of hub sizes");
assert(tag_radius - tag_d / 2 > ring_r + 1, "tag overlaps the ring: increase tag_radius");
assert(tag_radius + tag_d / 2 + tag_rim < 92, "tag reaches the rim, where the rollers run");

module tag_outline(extra) {
    translate([tag_radius, 0]) circle(d = tag_d + tag_clearance + extra);
}

// Opening on the side away from the arm; its edges are parallel, so are the ears.
module gap_cut() {
    translate([-3 * ring_r, -gap / 2]) square([3 * ring_r, gap]);
}

module face_2d() {
    difference() {
        offset(r = -5) offset(delta = 5) union() {     // soft inside corners
            circle(r = ring_r + lip);
            translate([0, -arm_w / 2]) square([tag_radius, arm_w]);
            tag_outline(2 * tag_rim);
        }
        circle(r = ring_r - ring_wall);
        gap_cut();
    }
}

module ears_2d() {
    x = -ring_r * cos(half_gap);
    for (s = [-1, 1])
        translate([x, s * (gap / 2 + ear_t / 2) - ear_t / 2]) square([ear, ear_t]);
}

module ring() {
    h = face_t + ring_depth;
    difference() {
        union() {
            cylinder(r = ring_r, h = h - lead_in);
            translate([0, 0, h - lead_in]) cylinder(r1 = ring_r, r2 = ring_r - 1.2, h = lead_in);
        }
        translate([0, 0, -1]) cylinder(r = ring_r - ring_wall, h = h + 2);
        translate([0, 0, -1]) linear_extrude(h + 2) gap_cut();
    }
    linear_extrude(h) ears_2d();
}

difference() {
    union() {
        linear_extrude(face_t) face_2d();
        ring();
    }
    translate([0, 0, skin]) linear_extrude(face_t) tag_outline(0);
}
