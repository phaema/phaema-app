# PHAEMA training courses

Interactive e-learning for six roles (estates surveyor, finance officer, maintenance and compliance, energy and
carbon, system administrator, viewer and contributor). Each module has walkthrough steps with the relevant part of the real screen
highlighted, a "try it yourself" exercise on the demonstration data, and a short quiz. Progress is kept in the
learner's browser.

- Content: `course.py`. Build: `python3 training/build.py`, which writes `static/training/index.html`.
- PHAEMA serves it at `/static/training/index.html`, linked from Help, Training courses.
- Screenshots: `static/training/img/<module>-<step>.jpg`, with highlight boxes in `boxes.json`. They were captured
  from the demonstration data with the Classic style; re-capture them when a screen changes. `capture.py` does this:
  give it the address of a running PHAEMA (same `DATABASE_URL`) and a JSON list of shots (name, user, page, the part to
  highlight, and whether it is for the training or the website tour). It needs Playwright and Chrome.
- Each step in `course.py` gives the demonstration user, the page address, the part of the page to highlight
  (a CSS selector), a title and the text. Addresses name records by their reference, such as
  `/properties/{property:DM-N01}/`, and `capture.py` looks up the numbers in whichever copy of the demonstration
  data it runs against. `python training/capture.py <address> course` re-captures every step; any it cannot
  capture are listed at the end, and their old pictures are kept. Screenshots are 1280 by 800, and the highlight box
  is the selected element's position as fractions of that.
- Before `capture.py`, load fresh demonstration data (`python manage.py load_demo_data --reset`) and run
  `python training/prepare.py`. It adds the few things the pictures need that the demonstration data does not have, such
  as an administrator who has yet to set up two-step sign-in and a trial import. Use a copy of PHAEMA kept for this, never
  a real one.
- After changing the style sheets, run `python manage.py collectstatic --noinput`, or the pictures show the old style.
- A step's user can also be `portal:<lease reference>` (a tenant in the portal) or `contractor:<name>` (a contractor's
  page). `find` in a JSON shot types words into the document reader's search box first.
- The help pages and the website have their own lists: `help-shots.json` and `website-shots.json`.
