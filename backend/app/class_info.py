"""Material stream routing and handling instructions for each TrashNet class."""

CLASS_INFO = {
    "cardboard": {
        "display_name": "Cardboard",
        "code": "OCC",
        "stream": "Fibre line · Corrugated cardboard",
        "recyclable": True,
        "handling": "Flatten and bale. Keep dry; divert wet or food-soiled pieces to residual.",
    },
    "glass": {
        "display_name": "Glass",
        "code": "GLS",
        "stream": "Glass cullet",
        "recyclable": True,
        "handling": "Remove caps and lids. Keep ceramics, mirrors and window glass out of the cullet stream.",
    },
    "metal": {
        "display_name": "Metal",
        "code": "MET",
        "stream": "Metals · Ferrous / non-ferrous",
        "recyclable": True,
        "handling": "Route via magnetic and eddy-current separation. Aerosol cans must be fully empty.",
    },
    "paper": {
        "display_name": "Paper",
        "code": "MXP",
        "stream": "Fibre line · Mixed paper",
        "recyclable": True,
        "handling": "Keep dry and free of film. Waxed, laminated or food-soiled paper goes to residual.",
    },
    "plastic": {
        "display_name": "Plastic",
        "code": "PLA",
        "stream": "Plastics · Rigid containers",
        "recyclable": True,
        "handling": "Check the resin code. Divert films and flexible packaging to the film line.",
    },
    "trash": {
        "display_name": "Residual",
        "code": "RES",
        "stream": "Residual · Landfill / RDF",
        "recyclable": False,
        "handling": "Not recoverable in this facility. Route to the residual waste stream.",
    },
}


def info_for(label: str) -> dict:
    return CLASS_INFO.get(label, {
        "display_name": label.title(),
        "code": label[:3].upper(),
        "stream": "Unassigned",
        "recyclable": False,
        "handling": "No routing defined for this class. Hold for manual inspection.",
    })
