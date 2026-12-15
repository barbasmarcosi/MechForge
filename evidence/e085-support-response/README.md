# E085 — Support stiffness, tolerance and loaded response

The required `support_response` check takes one version-1 declaration per
materialized guide or spindle. Two station stiffness lower bounds in N/m
and whole-horizon force upper bounds in N carry distinct input sources.
Moving and fixed dimensional errors, relative uncertainty and mount travel
are specified in metres. The check reads the matched station reactions
from the verified load-transfer chain and rejects a declared force cap if
any sampled reaction contradicts it.

The effective quasistatic model bounds elastic travel by the declared
force divided by the lower secant stiffness. Assembly play, dimensional
allowances and mount motion bound station displacement. The two station
envelopes bound midpoint shift and tilt on the small-rotation branch.
The E078 verifier checks the separate unloaded fit after tolerances.
The loaded response allows each support to take up play and transmit
its reaction.

| Development case | Guide center shift upper bound | Largest elastic travel bound | Result |
|---|---:|---:|---|
| Slider | 98.566 µm | 11.111 µm | Verified |
| Yoke | 138.566 µm | 11.111 µm | Verified |
| Slider with low declared stiffness | 200.510 µm | 125.000 µm | Insufficient response margin |
| Slider with a 0.010 N force cap | Outside model | Outside model | Rejected. Observed peak 0.948 N |

The spindle's conditional center shift bound is 63.566 µm in both
passing cases. Values use synthetic declared fixture data and preserve
the ideal dynamic reactions independently compared with Chrono. The
continuous force bound comes from the input declaration. The sampled
solver results cannot establish its coverage between samples. Physical
contact, bearing ratings, fatigue and feedback through the flexible
supports remain open.

[Response records](summary.json) · [Slider](slider.zip) · [Yoke](yoke.zip) ·
[Low stiffness](weak.zip) · [Contradicted force cap](undercapped.zip)
