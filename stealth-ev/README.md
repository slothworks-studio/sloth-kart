# SlothWorks Stealth EV — Full-Canopy Electric Recreation Vehicle

Parametric low-slung single-seat electric recreation vehicle engineered natively for **OSH Cut Laser Tube Cutting, CNC Tube Bending, and Faceted Sheet-Metal Body Covers** — styled with angular **F-117 Nighthawk / Tesla Roadster** planar facets and built around the **exact same `12.0" × 13.0"` quick-swap seat interface** as the `crash-couch` motion simulator.

## Variants & Live OSH Cut Designs

| Variant | Wheelbase × Track | Ground Clearance / Tires | Total Weight | Stealth Sheet Covers | Live OSH Cut 3D Tube Designer |
| --- | --- | --- | --- | --- | --- |
| **Paved Road** | `78" × 56"` | `4.0"` GC · `20" × 8"` street | `222 lb` | `9` (`0.060"` skin + `0.075"` undertray) | https://app.oshcut.com/tube-designer/?design=888da9a2-a622-433a-8e4f-42796b8e4690 |
| **Dirt / Off-Road** | `82" × 62"` | `8.5"` GC · `25" × 10"` off-road | `257 lb` | `9` (`0.060"` skin + `0.120"` steel skid pan) | https://app.oshcut.com/tube-designer/?design=f6c33f13-0378-4caa-ac53-652abd5c5b3f |

### Paved Road Variant Blueprint
![Stealth EV Paved Blueprint](build/stealth_ev_paved_blueprint.png)

### Dirt / Off-Road Variant Blueprint
![Stealth EV Dirt Blueprint](build/stealth_ev_dirt_blueprint.png)

## Key Engineering Highlights

1. **Full Fighter-Jet Stealth Canopy (Separate Hinged/Bolted Weldment):**
   - Swept `1.25" × 0.083"` 4130 Chromoly canopy arch mated via **4 horizontal bolted/hinged flange pairs** (front cowl L/R + Kamm-tail rear hinge L/R) with native `0.060"` steel roof & fastback spine panels and wide-open front windshield & side canopy bays for polycarbonate fighter-jet glazing.
2. **Integrated Full Independent Suspension & Coilover Shock Towers:**
   - Front & rear triangulated A-frame coilover shock towers (`18.2"` paved / `22.0"` tall long-travel dirt!) tied laterally by full-width strut braces, paired with `12 × 3/8"` outboard double-wishbone & coilover mounting flanges directly incorporated into the chassis bulkheads.
3. **Angular Faceted F-117 Stealth Sheet-Metal Bodywork (9 Native OSH Cut Covers):**
   - Every major exterior facet — pointed nose hood, sloped left/right sidepod battery decks, outer sidepod skirts, Kamm-tail rear motor deck, full-length belly skid pan, canopy roof, and fastback spine — is generated as a ready-to-cut OSH Cut steel sheet-metal cover directly in the same BOM.
4. **Shared Quick-Swap Crash-Couch Seat Interface + Dual Low-CG EV Battery Sidepods:**
   - Identical **`12.0" × 13.0"` (`4 × 3/8"` coplanar flanges)** seat mount datum as `crash-couch/` so your custom molded seat swaps straight between the home motion simulator and the electric vehicle.
   - Symmetric left/right faceted sidepod wings house balanced low-CG lithium battery packs, while the Kamm-tail rear bay provides `4 × 3/8"` coplanar flanges for a rear EV motor & inverter/gearbox.

## Usage

```bash
# Review both Paved & Dirt variants and render 4-view blueprints
python3 stealth-ev/oshcut_workflow.py --variant both

# Generate a custom wheelbase/track variant
python3 stealth-ev/oshcut_workflow.py --variant dirt --wheelbase-length 84 --track-width 64 --publish
```
