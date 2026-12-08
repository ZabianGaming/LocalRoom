# Develop panel scaffolding

## Current status

All panels now contain active manual adjustments. Lens Corrections adds manual
distortion, optical falloff and red/blue channel alignment. Transform adds all
seven prepared sliders and shared Constrain Crop. Calibration adds shadow tint
and primary hue/saturation. They use `CorrectionPanel.qml` and the registry in
`localroom/corrections.py`, with locally saved expansion states.

Automatic lens identification/profile correction, automatic aberration removal,
automatic/guided Upright, camera-specific calibration profiles, and toolbar
retouching/local-mask tools remain deferred. Disabled placeholder profile fields
were replaced by explicit availability notes. Algorithms are Localroom-specific.

References for this round:

- [Manual lens corrections](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/retouch-photos.html)
- [Transform controls](https://helpx.adobe.com/lightroom-classic/help/guided-upright-perspective-correction.html)
- [Shadow tint and primaries](https://helpx.adobe.com/lightroom-classic/help/image-tone-color.html)

## Historical scaffold notes

Effects is now active in `EffectsPanel.qml`, including all prepared vignette
styles/sliders and grain controls. Three panels remain UI-only. Vignette style
names retain the reference terminology but use Localroom's own algorithms.

Detail is now active in `DetailPanel.qml`: all ten prepared sharpening and
manual noise-reduction controls are implemented. Four panels remain UI-only.
The current CPU algorithms are Localroom-specific, not Adobe processing parity.

Color Grading is now active as well: all prepared sliders are implemented in
`GradingPanel.qml`, including Global, Blending and Balance. Five panels remain
UI-only. These sliders use Localroom's own tonal grading response.

Update: HSL/Color has graduated from this scaffold to an active mixer, with
Hue/Saturation/Luminance for all eight color ranges. It lives in `HslPanel.qml`
and uses the existing adjustment component. The six other panels remain UI-only.
The notes below document the original scaffold.

The supplied screenshot determines the order after the existing Tone Curve:
HSL/Color, Color Grading, Detail, Lens Corrections, Transform, Effects, Calibration.
These additions are UI placeholders; none are connected to image processing.
Expansion preferences use the existing local configuration file. Effects defaults
to expanded, the other new groups to collapsed. Numeric values are neutral layout
defaults, not copied edits from the screenshot or promised Adobe processing defaults.

Effects includes the screenshot's complete vignetting and grain control layout.
The other panels include core groupings confirmed against Adobe documentation:
HSL color bands; tonal color grading and blending; sharpening and manual noise
reduction; lens profile/manual correction; perspective transforms; primary-color
calibration. Advanced features such as lens defringe selectors, automatic lens
identification, grading wheels, and Adobe process-version choices remain open.
No Adobe profiles or algorithms are bundled or implied.

References consulted:

- [Develop module tools](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/develop-module-tools.html)
- [Effects, sharpening, noise reduction and lens corrections](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/retouch-photos.html)
- [HSL, color grading and calibration](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/image-tone-color.html)
- [Transform and Upright](https://www.adobe.com/learn/lightroom-classic/web/fix-lens-distortion-photo)

Validation: existing QML edit/export smoke test and tone-curve pointer test pass.
Expanded and collapsed all seven new groups with no QML file errors; visually
inspected Effects and the collapsed stack. Captures are under `artifacts/`.
