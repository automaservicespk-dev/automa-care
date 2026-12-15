# Mobile accessibility

The welcome screen uses a responsive reading width, a semantic heading and
light and dark color schemes. Text follows system scaling. Automated Flutter
tests check welcome-screen touch targets, labels and contrast, and exercise a
narrow dark layout with doubled text size.

The checks follow the [Flutter accessibility guidance](https://docs.flutter.dev/ui/accessibility)
and [testing guidance](https://docs.flutter.dev/ui/accessibility/accessibility-testing).
They cover the welcome screen. Profile forms and feature screens still need
screen-reader, contrast and large-text review. Physical Android TalkBack
testing and broader usability testing remain outstanding.
