"""UI-only Develop sections. No placeholder values enter image recipes."""

def slider(title, low=-100, high=100, value=0):
    return dict(kind='slider', title=title, low=low, high=high, value=value, options=[])

def choice(title, options):
    return dict(kind='choice', title=title, low=0, high=1, value=0, options=options)

def check(title):
    return dict(kind='check', title=title, low=0, high=1, value=0, options=[])

def section(title, controls):
    return dict(title=title, controls=controls)

def panel(key, title, sections, expanded=False):
    return dict(key=key, title=title, sections=sections, expanded=expanded)

PLACEHOLDER_PANELS = [
    panel('lens_corrections', 'LENS CORRECTIONS', [
        section('Profile', [check('Remove Chromatic Aberration'),check('Enable Profile Corrections'),
                            choice('Make',['Select lens make']),choice('Model',['Select lens model']),choice('Profile',['Select lens profile'])]),
        section('Manual', [slider('Distortion'),slider('Vignetting'),slider('Midpoint',0,100,50)])]),
    panel('transform', 'TRANSFORM', [
        section('Upright', [choice('Mode',['Off','Auto','Guided','Level','Vertical','Full'])]),
        section('Manual', [slider('Vertical'),slider('Horizontal'),slider('Rotate',-10,10),slider('Aspect'),
                           slider('Scale',50,150,100),slider('X Offset'),slider('Y Offset'),check('Constrain Crop')])]),
    panel('calibration', 'CALIBRATION', [section('Shadows',[slider('Tint')])] +
          [section(color+' Primary',[slider('Hue'),slider('Saturation')]) for color in ('Red','Green','Blue')]),
]
