const icons = {
    activity:
      '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2" />',
    archive:
      '<rect width="20" height="5" x="2" y="3" rx="1" />\n  <path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8" />\n  <path d="M10 12h4" />',
    'archive-restore':
      '<path d="M12 13v8" />\n  <path d="M20 8v11a2 2 0 0 1-2 2h-2" />\n  <path d="M4 8v11a2 2 0 0 0 2 2h2" />\n  <path d="m9 16 3-3 3 3" />\n  <rect x="2" y="3" width="20" height="5" rx="1" />',
    'arrow-down': '<path d="M12 5v14" />\n  <path d="m19 12-7 7-7-7" />',
    'arrow-down-left': '<path d="M17 7 7 17" />\n  <path d="M17 17H7V7" />',
    'arrow-down-right': '<path d="m7 7 10 10" />\n  <path d="M17 7v10H7" />',
    'arrow-down-wide-narrow':
      '<path d="m3 16 4 4 4-4" />\n  <path d="M7 20V4" />\n  <path d="M11 4h10" />\n  <path d="M11 8h7" />\n  <path d="M11 12h4" />',
    'arrow-left': '<path d="m12 19-7-7 7-7" />\n  <path d="M19 12H5" />',
    'arrow-left-right':
      '<path d="M8 3 4 7l4 4" />\n  <path d="M4 7h16" />\n  <path d="m16 21 4-4-4-4" />\n  <path d="M20 17H4" />',
    'arrow-right': '<path d="M5 12h14" />\n  <path d="m12 5 7 7-7 7" />',
    'arrow-up': '<path d="m5 12 7-7 7 7" />\n  <path d="M12 19V5" />',
    'arrow-up-down':
      '<path d="m21 16-4 4-4-4" />\n  <path d="M17 20V4" />\n  <path d="m3 8 4-4 4 4" />\n  <path d="M7 4v16" />',
    'arrow-up-left': '<path d="M7 17V7h10" />\n  <path d="M17 17 7 7" />',
    'arrow-up-right': '<path d="M7 7h10v10" />\n  <path d="M7 17 17 7" />',
    'at-sign': '<circle cx="12" cy="12" r="4" />\n  <path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-4 8" />',
    'badge-alert':
      '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76" />\n  <line x1="12" x2="12" y1="8" y2="12" />\n  <line x1="12" x2="12.01" y1="16" y2="16" />',
    'badge-check':
      '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76" />\n  <path d="m16 9-5.5 5.5L8 12" />',
    'badge-dollar-sign':
      '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76" />\n  <path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8" />\n  <path d="M12 18V6" />',
    'badge-info':
      '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76" />\n  <line x1="12" x2="12" y1="16" y2="12" />\n  <line x1="12" x2="12.01" y1="8" y2="8" />',
    'badge-percent':
      '<path d="M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76" />\n  <path d="m15 9-6 6" />\n  <path d="M9 9h.01" />\n  <path d="M15 15h.01" />',
    ban: '<circle cx="12" cy="12" r="10" />\n  <path d="M4.929 4.929 19.07 19.071" />',
    banknote:
      '<rect width="20" height="12" x="2" y="6" rx="2" />\n  <circle cx="12" cy="12" r="2" />\n  <path d="M6 12h.01M18 12h.01" />',
    'banknote-arrow-down':
      '<path d="M12 18H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5" />\n  <path d="m16 19 3 3 3-3" />\n  <path d="M18 12h.01" />\n  <path d="M19 16v6" />\n  <path d="M6 12h.01" />\n  <circle cx="12" cy="12" r="2" />',
    bell: '<path d="M10.268 21a2 2 0 0 0 3.464 0" />\n  <path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326" />',
    'bell-dot':
      '<path d="M10.268 21a2 2 0 0 0 3.464 0" />\n  <path d="M11.68 2.009A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673c-.824-.85-1.678-1.731-2.21-3.348" />\n  <circle cx="18" cy="5" r="3" />',
    'bell-off':
      '<path d="M10.268 21a2 2 0 0 0 3.464 0" />\n  <path d="M17 17H4a1 1 0 0 1-.74-1.673C4.59 13.956 6 12.499 6 8a6 6 0 0 1 .258-1.742" />\n  <path d="m2 2 20 20" />\n  <path d="M8.668 3.01A6 6 0 0 1 18 8c0 2.687.77 4.653 1.707 6.05" />',
    'bell-ring':
      '<path d="M10.268 21a2 2 0 0 0 3.464 0" />\n  <path d="M22 8c0-2.3-.8-4.3-2-6" />\n  <path d="M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326" />\n  <path d="M4 2C2.8 3.7 2 5.7 2 8" />',
    binary:
      '<rect x="14" y="14" width="4" height="6" rx="2" />\n  <rect x="6" y="4" width="4" height="6" rx="2" />\n  <path d="M6 20h4" />\n  <path d="M14 10h4" />\n  <path d="M6 14h2v6" />\n  <path d="M14 4h2v6" />',
    bitcoin:
      '<path d="M11.767 19.089c4.924.868 6.14-6.025 1.216-6.894m-1.216 6.894L5.86 18.047m5.908 1.042-.347 1.97m1.563-8.864c4.924.869 6.14-6.025 1.215-6.893m-1.215 6.893-3.94-.694m5.155-6.2L8.29 4.26m5.908 1.042.348-1.97M7.48 20.364l3.126-17.727" />',
    'book-marked':
      '<path d="M10 2v7.751a.25.25 0 0 0 .407.195l2.28-1.834a.5.5 0 0 1 .627 0l2.28 1.834A.25.25 0 0 0 16 9.751V2" />\n  <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H19a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H6.5a1 1 0 0 1 0-5H20" />',
    'book-open':
      '<path d="M12 5v16" />\n  <path d="M20.001 19A2 2 0 0 0 22 17V5a2 2 0 0 0-1.999-2L16 3.002A5 5 0 0 0 12 5a5 5 0 0 0-4-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 1.999 2H8a5 5 0 0 1 4 2 5 5 0 0 1 4-2z" />',
    'book-open-text':
      '<path d="M12 5v16" />\n  <path d="M16 13h2" />\n  <path d="M16 9h2" />\n  <path d="M20.001 19A2 2 0 0 0 22 17V5a2 2 0 0 0-1.999-2L16 3.002A5 5 0 0 0 12 5a5 5 0 0 0-4-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 1.999 2H8a5 5 0 0 1 4 2 5 5 0 0 1 4-2z" />\n  <path d="M6 13h2" />\n  <path d="M6 9h2" />',
    bot: '<path d="M12 8V4H8" />\n  <rect width="16" height="12" x="4" y="8" rx="2" />\n  <path d="M2 14h2" />\n  <path d="M20 14h2" />\n  <path d="M15 13v2" />\n  <path d="M9 13v2" />',
    'bot-message-square':
      '<path d="M12 6V2H8" />\n  <path d="M15 11v2" />\n  <path d="M2 12h2" />\n  <path d="M20 12h2" />\n  <path d="M20 16a2 2 0 0 1-2 2H8.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 4 20.286V8a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2z" />\n  <path d="M9 11v2" />',
    boxes:
      '<path d="M2.97 12.92A2 2 0 0 0 2 14.63v3.24a2 2 0 0 0 .97 1.71l3 1.8a2 2 0 0 0 2.06 0L12 19v-5.5l-5-3z" />\n  <path d="m7 16.5-4.74-2.85" />\n  <path d="m7 16.5 5-3" />\n  <path d="M7 16.5v5.17" />\n  <path d="M12 13.5V19l3.97 2.38a2 2 0 0 0 2.06 0l3-1.8a2 2 0 0 0 .97-1.71v-3.24a2 2 0 0 0-.97-1.71L17 10.5z" />\n  <path d="m17 16.5-5-3" />\n  <path d="m17 16.5 4.74-2.85" />\n  <path d="M17 16.5v5.17" />\n  <path d="M7.97 4.42A2 2 0 0 0 7 6.13v4.37l5 3 5-3V6.13a2 2 0 0 0-.97-1.71l-3-1.8a2 2 0 0 0-2.06 0z" />\n  <path d="M12 8 7.26 5.15" />\n  <path d="m12 8 4.74-2.85" />\n  <path d="M12 13.5V8" />',
    cable:
      '<path d="M17 19a1 1 0 0 1-1-1v-2a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2a1 1 0 0 1-1 1z" />\n  <path d="M17 21v-2" />\n  <path d="M19 14V6.5a1 1 0 0 0-7 0v11a1 1 0 0 1-7 0V10" />\n  <path d="M21 21v-2" />\n  <path d="M3 5V3" />\n  <path d="M4 10a2 2 0 0 1-2-2V6a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2a2 2 0 0 1-2 2z" />\n  <path d="M7 5V3" />',
    'calendar-check-2':
      '<path d="M19 3H5" />\n  <path d="M21 13V5" />\n  <path d="M21 5a2 2 0 0 0-2-2" />\n  <path d="M3 19a2 2 0 0 0 2 2" />\n  <path d="M3 5v14" />\n  <path d="M5 3a2 2 0 0 0-2 2" />\n  <path d="m16 19 2 2 4-4" />\n  <path d="M16 2v3" />\n  <path d="M3 9h18" />\n  <path d="M5 21h7.5" />\n  <path d="M8 2v3" />',
    'calendar-clock':
      '<path d="M16 2v3" />\n  <path d="M17 15.5v1.7l1 .625" />\n  <path d="M21 8.936V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h3.935" />\n  <path d="M3 9h9.873" />\n  <path d="M8 2v3" />\n  <circle cx="17" cy="17" r="5" />',
    'calendar-days':
      '<path d="M8 2v3" />\n  <path d="M16 2v3" />\n  <rect x="3" y="3" width="18" height="18" rx="2" />\n  <path d="M3 9h18" />\n  <path d="M8 13h.01" />\n  <path d="M12 13h.01" />\n  <path d="M16 13h.01" />\n  <path d="M8 17h.01" />\n  <path d="M12 17h.01" />\n  <path d="M16 17h.01" />',
    'calendar-plus-2':
      '<path d="M8 2v3" />\n  <path d="M16 2v3" />\n  <rect x="3" y="3" width="18" height="18" rx="2" />\n  <path d="M3 9h18" />\n  <path d="M10 15h4" />\n  <path d="M12 13v4" />',
    'calendar-range':
      '<rect x="3" y="3" width="18" height="18" rx="2" />\n  <path d="M16 2v3" />\n  <path d="M3 9h18" />\n  <path d="M8 2v3" />\n  <path d="M17 13h-6" />\n  <path d="M13 17H7" />\n  <path d="M7 13h.01" />\n  <path d="M17 17h.01" />',
    'chart-area':
      '<path d="M3 3v16a2 2 0 0 0 2 2h16" />\n  <path d="M7 11.207a.5.5 0 0 1 .146-.353l2-2a.5.5 0 0 1 .708 0l3.292 3.292a.5.5 0 0 0 .708 0l4.292-4.292a.5.5 0 0 1 .854.353V16a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1z" />',
    'chart-column':
      '<path d="M3 3v16a2 2 0 0 0 2 2h16" />\n  <path d="M18 17V9" />\n  <path d="M13 17V5" />\n  <path d="M8 17v-3" />',
    'chart-column-big':
      '<path d="M3 3v16a2 2 0 0 0 2 2h16" />\n  <rect x="15" y="5" width="4" height="12" rx="1" />\n  <rect x="7" y="8" width="4" height="9" rx="1" />',
    'chart-column-increasing':
      '<path d="M13 17V9" />\n  <path d="M18 17V5" />\n  <path d="M3 3v16a2 2 0 0 0 2 2h16" />\n  <path d="M8 17v-3" />',
    'chart-line': '<path d="M3 3v16a2 2 0 0 0 2 2h16" />\n  <path d="m19 9-5 5-4-4-3 3" />',
    'chart-no-axes-column': '<path d="M5 21v-6" />\n  <path d="M12 21V3" />\n  <path d="M19 21V9" />',
    'chart-no-axes-combined':
      '<path d="M12 16v5" />\n  <path d="M16 14.639V21" />\n  <path d="M20 10.656V21" />\n  <path d="m22 3-8.646 8.646a.5.5 0 0 1-.708 0L9.354 8.354a.5.5 0 0 0-.707 0L2 15" />\n  <path d="M4 18.463V21" />\n  <path d="M8 14.656V21" />',
    'chart-pie':
      '<path d="M21 12c.552 0 1.005-.449.95-.998a10 10 0 0 0-8.953-8.951c-.55-.055-.998.398-.998.95v8a1 1 0 0 0 1 1z" />\n  <path d="M21.21 15.89A10 10 0 1 1 8 2.83" />',
    'chart-spline':
      '<path d="M3 3v16a2 2 0 0 0 2 2h16" />\n  <path d="M7 16c.5-2 1.5-7 4-7 2 0 2 3 4 3 2.5 0 4.5-5 5-7" />',
    check: '<path d="M20 6 9 17l-5-5" />',
    'check-check': '<path d="M18 6 7 17l-5-5" />\n  <path d="m22 10-7.5 7.5L13 16" />',
    'chevron-down': '<path d="m6 9 6 6 6-6" />',
    'chevron-left': '<path d="m15 18-6-6 6-6" />',
    'chevron-right': '<path d="m9 18 6-6-6-6" />',
    'chevron-up': '<path d="m18 15-6-6-6 6" />',
    'chevrons-left': '<path d="m11 17-5-5 5-5" />\n  <path d="m18 17-5-5 5-5" />',
    'chevrons-right': '<path d="m6 17 5-5-5-5" />\n  <path d="m13 17 5-5-5-5" />',
    'chevrons-up-down': '<path d="m7 15 5 5 5-5" />\n  <path d="m7 9 5-5 5 5" />',
    'circle-alert':
      '<circle cx="12" cy="12" r="10" />\n  <line x1="12" x2="12" y1="8" y2="12" />\n  <line x1="12" x2="12.01" y1="16" y2="16" />',
    'circle-arrow-left':
      '<circle cx="12" cy="12" r="10" />\n  <path d="m12 8-4 4 4 4" />\n  <path d="M16 12H8" />',
    'circle-arrow-right':
      '<circle cx="12" cy="12" r="10" />\n  <path d="m12 16 4-4-4-4" />\n  <path d="M8 12h8" />',
    'circle-check': '<circle cx="12" cy="12" r="10" />\n  <path d="m16 9-5.5 5.5L8 12" />',
    'circle-check-big': '<path d="M21.801 10A10 10 0 1 1 17 3.335" />\n  <path d="m9 11 3 3L22 4" />',
    'circle-dashed':
      '<path d="M10.1 2.182a10 10 0 0 1 3.8 0" />\n  <path d="M13.9 21.818a10 10 0 0 1-3.8 0" />\n  <path d="M17.609 3.721a10 10 0 0 1 2.69 2.7" />\n  <path d="M2.182 13.9a10 10 0 0 1 0-3.8" />\n  <path d="M20.279 17.609a10 10 0 0 1-2.7 2.69" />\n  <path d="M21.818 10.1a10 10 0 0 1 0 3.8" />\n  <path d="M3.721 6.391a10 10 0 0 1 2.7-2.69" />\n  <path d="M6.391 20.279a10 10 0 0 1-2.69-2.7" />',
    'circle-dollar-sign':
      '<circle cx="12" cy="12" r="10" />\n  <path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8" />\n  <path d="M12 18V6" />',
    'circle-dot': '<circle cx="12" cy="12" r="1" />\n  <circle cx="12" cy="12" r="10" />',
    'circle-help':
      '<circle cx="12" cy="12" r="10" />\n  <path d="M9 9.5a3 2.5 0 0 1 6 0c0 2-2 2-3 3.5" />\n  <path d="M12 17h.01" />',
    'circle-minus': '<circle cx="12" cy="12" r="10" />\n  <path d="M8 12h8" />',
    'circle-pause':
      '<circle cx="12" cy="12" r="10" />\n  <line x1="10" x2="10" y1="15" y2="9" />\n  <line x1="14" x2="14" y1="15" y2="9" />',
    'circle-play':
      '<path d="M9 9.003a1 1 0 0 1 1.517-.859l4.997 2.997a1 1 0 0 1 0 1.718l-4.997 2.997A1 1 0 0 1 9 14.996z" />\n  <circle cx="12" cy="12" r="10" />',
    'circle-plus': '<circle cx="12" cy="12" r="10" />\n  <path d="M8 12h8" />\n  <path d="M12 8v8" />',
    'circle-question-mark':
      '<circle cx="12" cy="12" r="10" />\n  <path d="M9 9.5a3 2.5 0 0 1 6 0c0 2-2 2-3 3.5" />\n  <path d="M12 17h.01" />',
    'circle-user':
      '<circle cx="12" cy="12" r="10" />\n  <circle cx="12" cy="10" r="3" />\n  <path d="M7 20.662V19a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v1.662" />',
    'circle-user-round':
      '<path d="M17.925 20.056a6 6 0 0 0-11.851.001" />\n  <circle cx="12" cy="11" r="4" />\n  <circle cx="12" cy="12" r="10" />',
    'circle-x': '<circle cx="12" cy="12" r="10" />\n  <path d="m15 9-6 6" />\n  <path d="m9 9 6 6" />',
    'clipboard-check':
      '<rect width="8" height="4" x="8" y="2" rx="1" ry="1" />\n  <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" />\n  <path d="m9 14 2 2 4-4" />',
    'clipboard-clock':
      '<path d="M16 4h2a2 2 0 0 1 2 2v2.512" />\n  <path d="M17 15.5v1.7l1 .625" />\n  <path d="M8 4H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h3.516" />\n  <circle cx="17" cy="17" r="5" />\n  <rect x="8" y="2" width="8" height="4" rx="1" />',
    'clipboard-list':
      '<rect width="8" height="4" x="8" y="2" rx="1" ry="1" />\n  <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" />\n  <path d="M12 11h4" />\n  <path d="M12 16h4" />\n  <path d="M8 11h.01" />\n  <path d="M8 16h.01" />',
    'clock-3': '<circle cx="12" cy="12" r="10" />\n  <path d="M12 6v6h4" />',
    'clock-check':
      '<path d="M21.95 13a10 10 0 1 0-8.685 8.92" />\n  <path d="M12 6v6l4 2" />\n  <path d="m16 19 2 2 4-4" />',
    'cloud-check':
      '<path d="m17 15-5.5 5.5L9 18" />\n  <path d="M5.516 16.07A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 3.501 7.327" />',
    'cloud-cog':
      '<path d="m10.852 19.772-.383.924" />\n  <path d="m13.148 14.228.383-.923" />\n  <path d="M13.148 19.772a3 3 0 1 0-2.296-5.544l-.383-.923" />\n  <path d="m13.53 20.696-.382-.924a3 3 0 1 1-2.296-5.544" />\n  <path d="m14.772 15.852.923-.383" />\n  <path d="m14.772 18.148.923.383" />\n  <path d="M4.2 15.1a7 7 0 1 1 9.93-9.858A7 7 0 0 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.2" />\n  <path d="m9.228 15.852-.923-.383" />\n  <path d="m9.228 18.148-.923.383" />',
    'cloud-sync':
      '<path d="m17 18-1.535 1.605a5 5 0 0 1-8-1.5" />\n  <path d="M17 22v-4h-4" />\n  <path d="M20.996 15.251A4.5 4.5 0 0 0 17.495 8h-1.79a7 7 0 1 0-12.709 5.607" />\n  <path d="M7 10v4h4" />\n  <path d="m7 14 1.535-1.605a5 5 0 0 1 8 1.5" />',
    'cloud-upload':
      '<path d="M12 13v8" />\n  <path d="M5 16.75A7 7 0 1 1 15.71 9h1.79a4.5 4.5 0 0 1 1.5 8.742" />\n  <path d="m9 16 3-3 3 3" />',
    'code-xml': '<path d="m18 16 4-4-4-4" />\n  <path d="m6 8-4 4 4 4" />\n  <path d="m14.5 4-5 16" />',
    coins:
      '<path d="M13.744 17.736a6 6 0 1 1-7.48-7.48" />\n  <path d="M15 6h1v4" />\n  <path d="m6.134 14.768.866-.5 2 3.464" />\n  <circle cx="16" cy="8" r="6" />',
    compass:
      '<circle cx="12" cy="12" r="10" />\n  <path d="m16.24 7.76-1.804 5.411a2 2 0 0 1-1.265 1.265L7.76 16.24l1.804-5.411a2 2 0 0 1 1.265-1.265z" />',
    copy: '<rect width="14" height="14" x="8" y="8" rx="2" ry="2" />\n  <path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2" />',
    cpu: '<path d="M12 20v2" />\n  <path d="M12 2v2" />\n  <path d="M17 20v2" />\n  <path d="M17 2v2" />\n  <path d="M2 12h2" />\n  <path d="M2 17h2" />\n  <path d="M2 7h2" />\n  <path d="M20 12h2" />\n  <path d="M20 17h2" />\n  <path d="M20 7h2" />\n  <path d="M7 20v2" />\n  <path d="M7 2v2" />\n  <rect x="4" y="4" width="16" height="16" rx="2" />\n  <rect x="8" y="8" width="8" height="8" rx="1" />',
    'credit-card':
      '<rect width="20" height="14" x="2" y="5" rx="2" />\n  <line x1="2" x2="22" y1="10" y2="10" />\n  <path d="M6 14h2" />',
    database:
      '<ellipse cx="12" cy="5" rx="9" ry="3" />\n  <path d="M3 5v14a9 3 0 0 0 18 0V5" />\n  <path d="M3 12a9 3 0 0 0 18 0" />',
    'database-backup':
      '<ellipse cx="12" cy="5" rx="9" ry="3" />\n  <path d="M3 12a9 3 0 0 0 5 2.69" />\n  <path d="M21 9.3V5" />\n  <path d="M3 5v14a9 3 0 0 0 6.47 2.88" />\n  <path d="M12 12v4h4" />\n  <path d="M13 20a5 5 0 0 0 9-3 4.5 4.5 0 0 0-4.5-4.5c-1.33 0-2.54.54-3.41 1.41L12 16" />',
    'database-zap':
      '<ellipse cx="12" cy="5" rx="9" ry="3" />\n  <path d="M3 5v14a9 3 0 0 0 12 2.84" />\n  <path d="M21 5v3" />\n  <path d="m21 12-3 5h4l-3 5" />\n  <path d="M3 12a9 3 0 0 0 11.59 2.87" />',
    download:
      '<path d="M12 15V3" />\n  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />\n  <path d="m7 10 5 5 5-5" />',
    ellipsis:
      '<circle cx="12" cy="12" r="1" />\n  <circle cx="19" cy="12" r="1" />\n  <circle cx="5" cy="12" r="1" />',
    expand:
      '<path d="m15 15 6 6" />\n  <path d="m15 9 6-6" />\n  <path d="M21 16v5h-5" />\n  <path d="M21 8V3h-5" />\n  <path d="M3 16v5h5" />\n  <path d="m3 21 6-6" />\n  <path d="M3 8V3h5" />\n  <path d="M9 9 3 3" />',
    'external-link':
      '<path d="M15 3h6v6" />\n  <path d="M10 14 21 3" />\n  <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />',
    eye: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0" />\n  <circle cx="12" cy="12" r="3" />',
    'eye-off':
      '<path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.8 10.8 0 0 1-1.444 2.49" />\n  <path d="M14.084 14.158a3 3 0 0 1-4.242-4.242" />\n  <path d="M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143" />\n  <path d="m2 2 20 20" />',
    'file-chart-column':
      '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M8 18v-1" />\n  <path d="M12 18v-6" />\n  <path d="M16 18v-3" />',
    'file-check-2':
      '<path d="M10.5 22H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.706.706l3.588 3.588A2.4 2.4 0 0 1 20 8v6" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="m14 20 2 2 4-4" />',
    'file-clock':
      '<path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M14.5 22H18a2 2 0 0 0 2-2V8a2.4 2.4 0 0 0-.706-1.706l-3.588-3.588A2.4 2.4 0 0 0 14 2H6a2 2 0 0 0-2 2v4.512" />\n  <path d="M7 15.5v1.7l1 .625" />\n  <circle cx="7" cy="17" r="5" />',
    'file-cog':
      '<path d="M15 8a1 1 0 0 1-1-1V2a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8z" />\n  <path d="M20 8v12a2 2 0 0 1-2 2h-4.182" />\n  <path d="m3.305 19.53.923-.382" />\n  <path d="M4 10.592V4a2 2 0 0 1 2-2h8" />\n  <path d="m4.228 16.852-.924-.383" />\n  <path d="m5.852 15.228-.383-.923" />\n  <path d="m5.852 20.772-.383.924" />\n  <path d="m8.148 15.228.383-.923" />\n  <path d="m8.53 21.696-.382-.924" />\n  <path d="m9.773 16.852.922-.383" />\n  <path d="m9.773 19.148.922.383" />\n  <circle cx="7" cy="18" r="3" />',
    'file-down':
      '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M12 18v-6" />\n  <path d="m9 15 3 3 3-3" />',
    'file-lock':
      '<path d="M4 9.8V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.706.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2h-3" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M9 17v-2a2 2 0 0 0-4 0v2" />\n  <rect width="8" height="5" x="3" y="17" rx="1" />',
    'file-lock-2':
      '<path d="M4 9.8V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.706.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2h-3" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M9 17v-2a2 2 0 0 0-4 0v2" />\n  <rect width="8" height="5" x="3" y="17" rx="1" />',
    'file-search':
      '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <circle cx="11.5" cy="14.5" r="2.5" />\n  <path d="M13.3 16.3 15 18" />',
    'file-spreadsheet':
      '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M8 13h2" />\n  <path d="M14 13h2" />\n  <path d="M8 17h2" />\n  <path d="M14 17h2" />',
    'file-text':
      '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M10 9H8" />\n  <path d="M16 13H8" />\n  <path d="M16 17H8" />',
    'file-up':
      '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" />\n  <path d="M14 2v5a1 1 0 0 0 1 1h5" />\n  <path d="M12 12v6" />\n  <path d="m15 15-3-3-3 3" />',
    files:
      '<path d="M15 2h-4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V8" />\n  <path d="M16.706 2.706A2.4 2.4 0 0 0 15 2v5a1 1 0 0 0 1 1h5a2.4 2.4 0 0 0-.706-1.706z" />\n  <path d="M5 7a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h8a2 2 0 0 0 1.732-1" />',
    fingerprint:
      '<path d="M12 10a2 2 0 0 0-2 2c0 1.02-.1 2.51-.26 4" />\n  <path d="M14 13.12c0 2.38 0 6.38-1 8.88" />\n  <path d="M17.29 21.02c.12-.6.43-2.3.5-3.02" />\n  <path d="M2 12a10 10 0 0 1 18-6" />\n  <path d="M2 16h.01" />\n  <path d="M21.8 16c.2-2 .131-5.354 0-6" />\n  <path d="M5 19.5C5.5 18 6 15 6 12a6 6 0 0 1 .34-2" />\n  <path d="M8.65 22c.21-.66.45-1.32.57-2" />\n  <path d="M9 6.8a6 6 0 0 1 9 5.2v2" />',
    'folder-clock':
      '<path d="M17 15.5v1.7l1 .625" />\n  <path d="M8.512 20H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H20a2 2 0 0 1 2 2v1.516" />\n  <circle cx="17" cy="17" r="5" />',
    'folder-open':
      '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2" />',
    'folder-search':
      '<path d="M10.7 20H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H20a2 2 0 0 1 2 2v4.1" />\n  <path d="m21 21-1.9-1.9" />\n  <circle cx="17" cy="17" r="3" />',
    'gallery-vertical-end':
      '<path d="M7 2h10" />\n  <path d="M5 6h14" />\n  <rect width="18" height="12" x="3" y="10" rx="2" />',
    gauge: '<path d="m12 14 4-4" />\n  <path d="M3.34 19a10 10 0 1 1 17.32 0" />',
    gift: '<path d="M12 7v14" />\n  <path d="M20 11v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8" />\n  <path d="M7.5 7a1 1 0 0 1 0-5A4.8 8 0 0 1 12 7a4.8 8 0 0 1 4.5-5 1 1 0 0 1 0 5" />\n  <rect x="3" y="7" width="18" height="4" rx="1" />',
    globe:
      '<circle cx="12" cy="12" r="10" />\n  <path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20" />\n  <path d="M2 12h20" />',
    'globe-2':
      '<path d="M21.54 15H17a2 2 0 0 0-2 2v4.54" />\n  <path d="M7 3.34V5a3 3 0 0 0 3 3 2 2 0 0 1 2 2c0 1.1.9 2 2 2a2 2 0 0 0 2-2c0-1.1.9-2 2-2h3.17" />\n  <path d="M11 21.95V18a2 2 0 0 0-2-2 2 2 0 0 1-2-2v-1a2 2 0 0 0-2-2H2.05" />\n  <circle cx="12" cy="12" r="10" />',
    'globe-lock':
      '<path d="M15.686 15A14.5 14.5 0 0 1 12 22a14.5 14.5 0 0 1 0-20 10 10 0 1 0 9.542 13" />\n  <path d="M2 12h8.5" />\n  <path d="M20 6V4a2 2 0 1 0-4 0v2" />\n  <rect width="8" height="5" x="14" y="6" rx="1" />',
    'grid-2x2':
      '<path d="M12 3v18" />\n  <path d="M3 12h18" />\n  <rect x="3" y="3" width="18" height="18" rx="2" />',
    'hand-coins':
      '<path d="M11 15h2a2 2 0 1 0 0-4h-3c-.6 0-1.1.2-1.4.6L3 17" />\n  <path d="m7 21 1.6-1.4c.3-.4.8-.6 1.4-.6h4c1.1 0 2.1-.4 2.8-1.2l4.6-4.4a2 2 0 0 0-2.75-2.91l-4.2 3.9" />\n  <path d="m2 16 6 6" />\n  <circle cx="16" cy="9" r="2.9" />\n  <circle cx="6" cy="5" r="3" />',
    'hard-drive':
      '<path d="M10 16h.01" />\n  <path d="M2.212 11.577a2 2 0 0 0-.212.896V18a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-5.527a2 2 0 0 0-.212-.896L18.55 5.11A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z" />\n  <path d="M21.946 12.013H2.054" />\n  <path d="M6 16h.01" />',
    'hard-drive-download':
      '<path d="M10 18h.01" />\n  <path d="M12 2v8" />\n  <path d="m15 7-3 3-3-3" />\n  <path d="M6 18h.01" />\n  <rect x="2" y="14" width="20" height="8" rx="2" />',
    headphones:
      '<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3" />',
    headset:
      '<path d="M3 11h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zm0 0a9 9 0 1 1 18 0m0 0v5a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2z" />\n  <path d="M21 16v2a4 4 0 0 1-4 4h-5" />',
    'heart-pulse':
      '<path d="M2 9.5a5.5 5.5 0 0 1 9.591-3.676.56.56 0 0 0 .818 0A5.49 5.49 0 0 1 22 9.5c0 2.29-1.5 4-3 5.5l-5.492 5.313a2 2 0 0 1-3 .019L5 15c-1.5-1.5-3-3.2-3-5.5" />\n  <path d="M3.22 13H9.5l.5-1 2 4.5 2-7 1.5 3.5h5.27" />',
    hexagon:
      '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16" />',
    history:
      '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />\n  <path d="M3 3v5h5" />\n  <path d="M12 7v5l4 2" />',
    hourglass:
      '<path d="M5 22h14" />\n  <path d="M5 2h14" />\n  <path d="M17 22v-4.172a2 2 0 0 0-.586-1.414L12 12l-4.414 4.414A2 2 0 0 0 7 17.828V22" />\n  <path d="M7 2v4.172a2 2 0 0 0 .586 1.414L12 12l4.414-4.414A2 2 0 0 0 17 6.172V2" />',
    house:
      '<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8" />\n  <path d="M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />',
    image:
      '<rect width="18" height="18" x="3" y="3" rx="2" ry="2" />\n  <circle cx="9" cy="9" r="2" />\n  <path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21" />',
    'image-up':
      '<path d="M10.3 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10l-3.1-3.1a2 2 0 0 0-2.814.014L6 21" />\n  <path d="m14 19.5 3-3 3 3" />\n  <path d="M17 22v-5.5" />\n  <circle cx="9" cy="9" r="2" />',
    inbox:
      '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12" />\n  <path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11" />',
    info: '<circle cx="12" cy="12" r="10" />\n  <path d="M12 16v-4" />\n  <path d="M12 8h.01" />',
    key: '<path d="m2 21 9.6-9.6" />\n  <path d="m7.5 15.5 2.3 2.3a1 1 0 0 1 0 1.4l-2.1 2.1a1 1 0 0 1-1.4 0L4 19" />\n  <circle cx="15.5" cy="7.5" r="5.5" />',
    'key-round':
      '<path d="M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z" />\n  <circle cx="16.5" cy="7.5" r=".5" fill="currentColor" />',
    landmark:
      '<path d="M10 18v-7" />\n  <path d="M11.119 2.205a2 2 0 0 1 1.762 0l7.84 3.846A.5.5 0 0 1 20.5 7h-17a.5.5 0 0 1-.22-.949z" />\n  <path d="M14 18v-7" />\n  <path d="M18 18v-7" />\n  <path d="M3 22h18" />\n  <path d="M6 18v-7" />',
    layers:
      '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z" />\n  <path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12" />\n  <path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17" />',
    'layers-2':
      '<path d="M13 13.74a2 2 0 0 1-2 0L2.5 8.87a1 1 0 0 1 0-1.74L11 2.26a2 2 0 0 1 2 0l8.5 4.87a1 1 0 0 1 0 1.74z" />\n  <path d="m20 14.285 1.5.845a1 1 0 0 1 0 1.74L13 21.74a2 2 0 0 1-2 0l-8.5-4.87a1 1 0 0 1 0-1.74l1.5-.845" />',
    'layers-3':
      '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z" />\n  <path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12" />\n  <path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17" />',
    'layout-dashboard':
      '<rect width="7" height="9" x="3" y="3" rx="1" />\n  <rect width="7" height="5" x="14" y="3" rx="1" />\n  <rect width="7" height="9" x="14" y="12" rx="1" />\n  <rect width="7" height="5" x="3" y="16" rx="1" />',
    'life-buoy':
      '<circle cx="12" cy="12" r="10" />\n  <path d="m4.93 4.93 4.24 4.24" />\n  <path d="m14.83 9.17 4.24-4.24" />\n  <path d="m14.83 14.83 4.24 4.24" />\n  <path d="m9.17 14.83-4.24 4.24" />\n  <circle cx="12" cy="12" r="4" />',
    'line-chart': '<path d="M3 3v16a2 2 0 0 0 2 2h16" />\n  <path d="m19 9-5 5-4-4-3 3" />',
    link: '<path d="m11 6 1.5-1.5a5 5 0 0 1 8.415 3.51A5 5 0 0 1 19.5 11.5L18 13" />\n  <path d="m13 18-1.5 1.5a5 5 0 0 1-8.415-3.51A5 5 0 0 1 4.5 12.5L6 11" />\n  <path d="m9 15 6-6" />',
    'link-2':
      '<path d="M9 17H7A5 5 0 0 1 7 7h2" />\n  <path d="M15 7h2a5 5 0 1 1 0 10h-2" />\n  <line x1="8" x2="16" y1="12" y2="12" />',
    list: '<path d="M3 5h.01" />\n  <path d="M3 12h.01" />\n  <path d="M3 19h.01" />\n  <path d="M8 5h13" />\n  <path d="M8 12h13" />\n  <path d="M8 19h13" />',
    'list-check':
      '<path d="M16 5H3" />\n  <path d="M16 12H3" />\n  <path d="M11 19H3" />\n  <path d="m15 18 2 2 4-4" />',
    'list-checks':
      '<path d="M13 5h8" />\n  <path d="M13 12h8" />\n  <path d="M13 19h8" />\n  <path d="m3 17 2 2 4-4" />\n  <path d="m3 7 2 2 4-4" />',
    'list-filter': '<path d="M2 5h20" />\n  <path d="M6 12h12" />\n  <path d="M9 19h6" />',
    'list-filter-plus':
      '<path d="M12 5H2" />\n  <path d="M6 12h12" />\n  <path d="M9 19h6" />\n  <path d="M16 5h6" />\n  <path d="M19 8V2" />',
    'list-ordered':
      '<path d="M11 5h10" />\n  <path d="M11 12h10" />\n  <path d="M11 19h10" />\n  <path d="M4 4h1v5" />\n  <path d="M4 9h2" />\n  <path d="M6.5 20H3.4c0-1 2.6-1.925 2.6-3.5a1.5 1.5 0 0 0-2.6-1.02" />',
    'list-plus':
      '<path d="M16 5H3" />\n  <path d="M11 12H3" />\n  <path d="M16 19H3" />\n  <path d="M18 9v6" />\n  <path d="M21 12h-6" />',
    'list-restart':
      '<path d="M21 5H3" />\n  <path d="M7 12H3" />\n  <path d="M7 19H3" />\n  <path d="M12 18a5 5 0 0 0 9-3 4.5 4.5 0 0 0-4.5-4.5c-1.33 0-2.54.54-3.41 1.41L11 14" />\n  <path d="M11 10v4h4" />',
    'list-video':
      '<path d="M21 5H3" />\n  <path d="M10 12H3" />\n  <path d="M10 19H3" />\n  <path d="M15 12.003a1 1 0 0 1 1.517-.859l4.997 2.997a1 1 0 0 1 0 1.718l-4.997 2.997a1 1 0 0 1-1.517-.86z" />',
    'lock-keyhole':
      '<circle cx="12" cy="16" r="1" />\n  <rect x="3" y="10" width="18" height="12" rx="2" />\n  <path d="M7 10V7a5 5 0 0 1 10 0v3" />',
    'lock-keyhole-open':
      '<circle cx="12" cy="16" r="1" />\n  <rect width="18" height="12" x="3" y="10" rx="2" />\n  <path d="M7 10V7a5 5 0 0 1 9.33-2.5" />',
    'log-in':
      '<path d="m10 17 5-5-5-5" />\n  <path d="M15 12H3" />\n  <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4" />',
    'log-out':
      '<path d="m16 17 5-5-5-5" />\n  <path d="M21 12H9" />\n  <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />',
    mail: '<path d="m22 7-8.991 5.727a2 2 0 0 1-2.009 0L2 7" />\n  <rect x="2" y="4" width="20" height="16" rx="2" />',
    'mail-search':
      '<path d="M22 12.5V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v12c0 1.1.9 2 2 2h7.5" />\n  <path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7" />\n  <path d="M18 21a3 3 0 1 0 0-6 3 3 0 0 0 0 6" />\n  <circle cx="18" cy="18" r="3" />\n  <path d="m22 22-1.5-1.5" />',
    'map-pin':
      '<path d="M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0" />\n  <circle cx="12" cy="10" r="3" />',
    megaphone:
      '<path d="M11 6a13 13 0 0 0 8.4-2.8A1 1 0 0 1 21 4v12a1 1 0 0 1-1.6.8A13 13 0 0 0 11 14H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z" />\n  <path d="M6 14a12 12 0 0 0 2.4 7.2 2 2 0 0 0 3.2-2.4A8 8 0 0 1 10 14" />\n  <path d="M8 6v8" />',
    menu: '<path d="M4 5h16" />\n  <path d="M4 12h16" />\n  <path d="M4 19h16" />',
    'message-circle':
      '<path d="M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719" />',
    'messages-square':
      '<path d="M16 10a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 14.286V4a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z" />\n  <path d="M20 9a2 2 0 0 1 2 2v10.286a.71.71 0 0 1-1.212.502l-2.202-2.202A2 2 0 0 0 17.172 19H10a2 2 0 0 1-2-2v-1" />',
    minus: '<path d="M5 12h14" />',
    'monitor-check':
      '<path d="m9 10 2 2 4-4" />\n  <rect width="20" height="14" x="2" y="3" rx="2" />\n  <path d="M12 17v4" />\n  <path d="M8 21h8" />',
    'monitor-dot':
      '<path d="M12 17v4" />\n  <path d="M22 12.307V15a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h8.693" />\n  <path d="M8 21h8" />\n  <circle cx="19" cy="6" r="3" />',
    'monitor-smartphone':
      '<path d="M10 14v4" />\n  <path d="M18 5a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h7" />\n  <path d="M7 18h4" />\n  <rect x="15" y="9" width="7" height="12" rx="2" />',
    network:
      '<rect x="16" y="16" width="6" height="6" rx="1" />\n  <rect x="2" y="16" width="6" height="6" rx="1" />\n  <rect x="9" y="2" width="6" height="6" rx="1" />\n  <path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3" />\n  <path d="M12 12V8" />',
    'octagon-alert':
      '<path d="M12 16h.01" />\n  <path d="M12 8v4" />\n  <path d="M15.312 2a2 2 0 0 1 1.414.586l4.688 4.688A2 2 0 0 1 22 8.688v6.624a2 2 0 0 1-.586 1.414l-4.688 4.688a2 2 0 0 1-1.414.586H8.688a2 2 0 0 1-1.414-.586l-4.688-4.688A2 2 0 0 1 2 15.312V8.688a2 2 0 0 1 .586-1.414l4.688-4.688A2 2 0 0 1 8.688 2z" />',
    package:
      '<path d="M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z" />\n  <path d="M12 22V12" />\n  <polyline points="3.29 7 12 12 20.71 7" />\n  <path d="m7.5 4.27 9 5.15" />',
    'package-check':
      '<path d="M12 22V12" />\n  <path d="m16 17 2 2 4-4" />\n  <path d="M21 11.127V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.729l7 4a2 2 0 0 0 2 .001l1.32-.753" />\n  <path d="M3.29 7 12 12l8.71-5" />\n  <path d="m7.5 4.27 8.997 5.148" />',
    'package-open':
      '<path d="M12 22v-9" />\n  <path d="M15.17 2.21a1.67 1.67 0 0 1 1.63 0L21 4.57a1.93 1.93 0 0 1 0 3.36L8.82 14.79a1.66 1.66 0 0 1-1.64 0L3 12.43a1.93 1.93 0 0 1 0-3.36z" />\n  <path d="M20 13v3.87a2.06 2.06 0 0 1-1.11 1.83l-6 3.08a1.93 1.93 0 0 1-1.78 0l-6-3.08A2.06 2.06 0 0 1 4 16.87V13" />\n  <path d="M21 12.43a1.93 1.93 0 0 0 0-3.36L8.83 2.2a1.64 1.64 0 0 0-1.63 0L3 4.57a1.93 1.93 0 0 0 0 3.36l12.18 6.86a1.64 1.64 0 0 0 1.63 0z" />',
    'panel-left-open':
      '<rect width="18" height="18" x="3" y="3" rx="2" />\n  <path d="M9 3v18" />\n  <path d="m14 9 3 3-3 3" />',
    'panel-right': '<rect width="18" height="18" x="3" y="3" rx="2" />\n  <path d="M15 3v18" />',
    'panel-right-close':
      '<rect width="18" height="18" x="3" y="3" rx="2" />\n  <path d="M15 3v18" />\n  <path d="m8 9 3 3-3 3" />',
    'panel-right-open':
      '<rect width="18" height="18" x="3" y="3" rx="2" />\n  <path d="M15 3v18" />\n  <path d="m10 15-3-3 3-3" />',
    'panels-top-left':
      '<rect width="18" height="18" x="3" y="3" rx="2" />\n  <path d="M3 9h18" />\n  <path d="M9 21V9" />',
    pause:
      '<rect x="14" y="3" width="5" height="18" rx="1" />\n  <rect x="5" y="3" width="5" height="18" rx="1" />',
    pencil:
      '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z" />\n  <path d="m15 5 4 4" />',
    percent:
      '<line x1="19" x2="5" y1="5" y2="19" />\n  <circle cx="6.5" cy="6.5" r="2.5" />\n  <circle cx="17.5" cy="17.5" r="2.5" />',
    phone:
      '<path d="M13.832 16.568a1 1 0 0 0 1.213-.303l.355-.465A2 2 0 0 1 17 15h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2A18 18 0 0 1 2 4a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v3a2 2 0 0 1-.8 1.6l-.468.351a1 1 0 0 0-.292 1.233 14 14 0 0 0 6.392 6.384" />',
    play: '<path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z" />',
    'plug-zap':
      '<path d="M6.3 20.3a2.4 2.4 0 0 0 3.4 0L12 18l-6-6-2.3 2.3a2.4 2.4 0 0 0 0 3.4Z" />\n  <path d="m2 22 3-3" />\n  <path d="M7.5 13.5 10 11" />\n  <path d="M10.5 16.5 13 14" />\n  <path d="m18 3-4 4h6l-4 4" />',
    plus: '<path d="M5 12h14" />\n  <path d="M12 5v14" />',
    power: '<path d="M12 2v10" />\n  <path d="M18.4 6.6a9 9 0 1 1-12.77.04" />',
    'qr-code':
      '<rect width="5" height="5" x="3" y="3" rx="1" />\n  <rect width="5" height="5" x="16" y="3" rx="1" />\n  <rect width="5" height="5" x="3" y="16" rx="1" />\n  <path d="M21 16h-3a2 2 0 0 0-2 2v3" />\n  <path d="M21 21v.01" />\n  <path d="M12 7v3a2 2 0 0 1-2 2H7" />\n  <path d="M3 12h.01" />\n  <path d="M12 3h.01" />\n  <path d="M12 16v.01" />\n  <path d="M16 12h1" />\n  <path d="M21 12v.01" />\n  <path d="M12 21v-1" />',
    radio:
      '<path d="M16.247 7.761a6 6 0 0 1 0 8.478" />\n  <path d="M19.075 4.933a10 10 0 0 1 0 14.134" />\n  <path d="M4.925 19.067a10 10 0 0 1 0-14.134" />\n  <path d="M7.753 16.239a6 6 0 0 1 0-8.478" />\n  <circle cx="12" cy="12" r="2" />',
    'radio-tower':
      '<path d="M4.9 16.1C1 12.2 1 5.8 4.9 1.9" />\n  <path d="M7.8 4.7a6.14 6.14 0 0 0-.8 7.5" />\n  <circle cx="12" cy="9" r="2" />\n  <path d="M16.2 4.8c2 2 2.26 5.11.8 7.47" />\n  <path d="M19.1 1.9a9.96 9.96 0 0 1 0 14.1" />\n  <path d="M9.5 18h5" />\n  <path d="m8 22 4-11 4 11" />',
    receipt:
      '<path d="M12 17V7" />\n  <path d="M16 8h-6a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H8" />\n  <path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z" />',
    'receipt-text':
      '<path d="M13 16H8" />\n  <path d="M14 8H8" />\n  <path d="M16 12H8" />\n  <path d="M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z" />',
    'redo-2':
      '<path d="m15 14 5-5-5-5" />\n  <path d="M20 9H9.5A5.5 5.5 0 0 0 4 14.5 5.5 5.5 0 0 0 9.5 20H13" />',
    'refresh-cw':
      '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" />\n  <path d="M21 3v5h-5" />\n  <path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" />\n  <path d="M8 16H3v5" />',
    'repeat-2':
      '<path d="m2 9 3-3 3 3" />\n  <path d="M13 18H7a2 2 0 0 1-2-2V6" />\n  <path d="m22 15-3 3-3-3" />\n  <path d="M11 6h6a2 2 0 0 1 2 2v10" />',
    rocket:
      '<path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5" />\n  <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09" />\n  <path d="M9 12a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.4 22.4 0 0 1-4 2z" />\n  <path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 .05 5 .05" />',
    'rotate-ccw': '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />\n  <path d="M3 3v5h5" />',
    'rotate-ccw-key':
      '<path d="M12 7v6" />\n  <path d="M12 9h2" />\n  <path d="M3 12a9 9 0 1 0 9-9 9.74 9.74 0 0 0-6.74 2.74L3 8" />\n  <path d="M3 3v5h5" />\n  <circle cx="12" cy="15" r="2" />',
    'rotate-cw': '<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />\n  <path d="M21 3v5h-5" />',
    route:
      '<path d="M9 5h8.5a1 1 0 0 1 0 7h-11a1 1 0 0 0 0 7H15" />\n  <circle cx="18" cy="19" r="3" />\n  <circle cx="6" cy="5" r="3" />',
    'rows-3':
      '<rect width="18" height="18" x="3" y="3" rx="2" />\n  <path d="M21 9H3" />\n  <path d="M21 15H3" />',
    scale:
      '<path d="M12 3v18" />\n  <path d="m19 8 3 8a5 5 0 0 1-6 0zV7" />\n  <path d="M3 7h1a17 17 0 0 0 8-2 17 17 0 0 0 8 2h1" />\n  <path d="m5 8 3 8a5 5 0 0 1-6 0zV7" />\n  <path d="M7 21h10" />',
    'scan-eye':
      '<path d="M3 7V5a2 2 0 0 1 2-2h2" />\n  <path d="M17 3h2a2 2 0 0 1 2 2v2" />\n  <path d="M21 17v2a2 2 0 0 1-2 2h-2" />\n  <path d="M7 21H5a2 2 0 0 1-2-2v-2" />\n  <circle cx="12" cy="12" r="1" />\n  <path d="M18.944 12.33a1 1 0 0 0 0-.66 7.5 7.5 0 0 0-13.888 0 1 1 0 0 0 0 .66 7.5 7.5 0 0 0 13.888 0" />',
    'scan-heart':
      '<path d="M17 3h2a2 2 0 0 1 2 2v2" />\n  <path d="M21 17v2a2 2 0 0 1-2 2h-2" />\n  <path d="M3 7V5a2 2 0 0 1 2-2h2" />\n  <path d="M7 21H5a2 2 0 0 1-2-2v-2" />\n  <path d="M7.828 13.07A3 3 0 0 1 12 8.764a3 3 0 0 1 4.172 4.306l-3.447 3.62a1 1 0 0 1-1.449 0z" />',
    'scan-line':
      '<path d="M3 7V5a2 2 0 0 1 2-2h2" />\n  <path d="M17 3h2a2 2 0 0 1 2 2v2" />\n  <path d="M21 17v2a2 2 0 0 1-2 2h-2" />\n  <path d="M7 21H5a2 2 0 0 1-2-2v-2" />\n  <path d="M7 12h10" />',
    'scroll-text':
      '<path d="M15 12h-5" />\n  <path d="M15 8h-5" />\n  <path d="M19 17V5a2 2 0 0 0-2-2H4" />\n  <path d="M8 21h12a2 2 0 0 0 2-2v-1a1 1 0 0 0-1-1H11a1 1 0 0 0-1 1v1a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v2a1 1 0 0 0 1 1h3" />',
    search: '<path d="m21 21-4.34-4.34" />\n  <circle cx="11" cy="11" r="8" />',
    send: '<path d="M10.03 15.76a3 3 0 0 0-1.8-1.8l-5.71-2.08a1 1 0 0 1 .1-1.8l17-7a1 1 0 0 1 1.3 1.3l-7 17a1 1 0 0 1-1.86-.04z" />\n  <path d="M20.7 3.3 9.34 14.66" />',
    'send-horizontal':
      '<path d="M22 12H6" />\n  <path d="M3.1 5.43a1 1 0 0 1 1.28-1.35l17 7a1 1 0 0 1 0 1.84l-17 7a1 1 0 0 1-1.28-1.35l2.5-5.28a3 3 0 0 0 0-2.58z" />',
    server:
      '<rect width="20" height="8" x="2" y="2" rx="2" ry="2" />\n  <rect width="20" height="8" x="2" y="14" rx="2" ry="2" />\n  <line x1="6" x2="6.01" y1="6" y2="6" />\n  <line x1="6" x2="6.01" y1="18" y2="18" />',
    'server-cog':
      '<path d="m10.852 14.772-.383.923" />\n  <path d="M13.148 14.772a3 3 0 1 0-2.296-5.544l-.383-.923" />\n  <path d="m13.148 9.228.383-.923" />\n  <path d="m13.53 15.696-.382-.924a3 3 0 1 1-2.296-5.544" />\n  <path d="m14.772 10.852.923-.383" />\n  <path d="m14.772 13.148.923.383" />\n  <path d="M4.5 10H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v4a2 2 0 0 1-2 2h-.5" />\n  <path d="M4.5 14H4a2 2 0 0 0-2 2v4a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-4a2 2 0 0 0-2-2h-.5" />\n  <path d="M6 18h.01" />\n  <path d="M6 6h.01" />\n  <path d="m9.228 10.852-.923-.383" />\n  <path d="m9.228 13.148-.923.383" />',
    settings:
      '<path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915" />\n  <circle cx="12" cy="12" r="3" />',
    'settings-2':
      '<path d="M14 17H5" />\n  <path d="M19 7h-9" />\n  <circle cx="17" cy="17" r="3" />\n  <circle cx="7" cy="7" r="3" />',
    shield:
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />',
    'shield-alert':
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />\n  <path d="M12 8v4" />\n  <path d="M12 16h.01" />',
    'shield-ban':
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />\n  <path d="m4.243 5.21 14.39 12.472" />',
    'shield-check':
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />\n  <path d="m9 12 2 2 4-4" />',
    'shield-ellipsis':
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />\n  <path d="M8 12h.01" />\n  <path d="M12 12h.01" />\n  <path d="M16 12h.01" />',
    'shield-half':
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />\n  <path d="M12 22V2" />',
    'shield-off':
      '<path d="m2 2 20 20" />\n  <path d="M5 5a1 1 0 0 0-1 1v7c0 5 3.5 7.5 7.67 8.94a1 1 0 0 0 .67.01c2.35-.82 4.48-1.97 5.9-3.71" />\n  <path d="M9.309 3.652A12.3 12.3 0 0 0 11.24 2.28a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1v7a10 10 0 0 1-.08 1.264" />',
    'shield-plus':
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />\n  <path d="M9 12h6" />\n  <path d="M12 9v6" />',
    'shield-user':
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />\n  <path d="M6.376 18.91a6 6 0 0 1 11.249.003" />\n  <circle cx="12" cy="11" r="4" />',
    'shield-x':
      '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" />\n  <path d="m14.5 9.5-5 5" />\n  <path d="m9.5 9.5 5 5" />',
    'shopping-bag':
      '<path d="M16 10a4 4 0 0 1-8 0" />\n  <path d="M3.103 6.034h17.794" />\n  <path d="M3.4 5.467a2 2 0 0 0-.4 1.2V20a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6.667a2 2 0 0 0-.4-1.2l-2-2.667A2 2 0 0 0 17 2H7a2 2 0 0 0-1.6.8z" />',
    'shopping-cart':
      '<path d="m2.05 2.05 1.099-.028a1 1 0 0 1 1.008.815l2.69 14.347A1 1 0 0 0 7.83 18H18" />\n  <path d="M4.563 5h16.435a1 1 0 0 1 .981 1.204l-1.026 6.226A2 2 0 0 1 18.962 14H6.25" />\n  <circle cx="18" cy="20" r="2" />\n  <circle cx="8" cy="20" r="2" />',
    siren:
      '<path d="M7 18v-6a5 5 0 1 1 10 0v6" />\n  <path d="M5 21a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-1a2 2 0 0 0-2-2H7a2 2 0 0 0-2 2z" />\n  <path d="M21 12h1" />\n  <path d="M18.5 4.5 18 5" />\n  <path d="M2 12h1" />\n  <path d="M12 2v1" />\n  <path d="m4.929 4.929.707.707" />\n  <path d="M12 12v6" />',
    'sliders-horizontal':
      '<path d="M10 5H3" />\n  <path d="M12 19H3" />\n  <path d="M14 3v4" />\n  <path d="M16 17v4" />\n  <path d="M21 12h-9" />\n  <path d="M21 19h-5" />\n  <path d="M21 5h-7" />\n  <path d="M8 10v4" />\n  <path d="M8 12H3" />',
    smartphone: '<rect x="6" y="2" width="12" height="20" rx="2" ry="2" />\n  <path d="M12 18h.01" />',
    sparkles:
      '<path d="M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z" />\n  <path d="M20 2v4" />\n  <path d="M22 4h-4" />\n  <circle cx="4" cy="20" r="2" />',
    'square-arrow-out-up-right':
      '<path d="M21 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h6" />\n  <path d="m21 3-9 9" />\n  <path d="M15 3h6v6" />',
    'square-play':
      '<rect x="3" y="3" width="18" height="18" rx="2" />\n  <path d="M9 9.003a1 1 0 0 1 1.517-.859l4.997 2.997a1 1 0 0 1 0 1.718l-4.997 2.997A1 1 0 0 1 9 14.996z" />',
    tag: '<path d="M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z" />\n  <circle cx="7.5" cy="7.5" r=".5" fill="currentColor" />',
    tags: '<path d="M13.172 2a2 2 0 0 1 1.414.586l6.71 6.71a2.4 2.4 0 0 1 0 3.408l-4.592 4.592a2.4 2.4 0 0 1-3.408 0l-6.71-6.71A2 2 0 0 1 6 9.172V3a1 1 0 0 1 1-1z" />\n  <path d="M2 7v6.172a2 2 0 0 0 .586 1.414l6.71 6.71a2.4 2.4 0 0 0 3.191.193" />\n  <circle cx="10.5" cy="6.5" r=".5" fill="currentColor" />',
    target:
      '<circle cx="12" cy="12" r="10" />\n  <circle cx="12" cy="12" r="6" />\n  <circle cx="12" cy="12" r="2" />',
    'ticket-percent':
      '<path d="M2 9a3 3 0 1 1 0 6v2a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-2a3 3 0 1 1 0-6V7a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z" />\n  <path d="M9 9h.01" />\n  <path d="m15 9-6 6" />\n  <path d="M15 15h.01" />',
    timer:
      '<line x1="10" x2="14" y1="2" y2="2" />\n  <line x1="12" x2="15" y1="14" y2="11" />\n  <circle cx="12" cy="14" r="8" />',
    'timer-reset':
      '<path d="M10 2h4" />\n  <path d="M12 14v-4" />\n  <path d="M4 13a8 8 0 0 1 8-7 8 8 0 1 1-5.3 14L4 17.6" />\n  <path d="M9 17H4v5" />',
    'toggle-left': '<circle cx="9" cy="12" r="3" />\n  <rect width="20" height="14" x="2" y="5" rx="7" />',
    'trash-2':
      '<path d="M10 11v6" />\n  <path d="M14 11v6" />\n  <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" />\n  <path d="M3 6h18" />\n  <path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />',
    'trending-down': '<path d="M16 17h6v-6" />\n  <path d="m22 17-8.5-8.5-5 5L2 7" />',
    'trending-up': '<path d="M16 7h6v6" />\n  <path d="m22 7-8.5 8.5-5-5L2 17" />',
    'triangle-alert':
      '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3" />\n  <path d="M12 9v4" />\n  <path d="M12 17h.01" />',
    'undo-2':
      '<path d="M9 14 4 9l5-5" />\n  <path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5 5.5 5.5 0 0 1-5.5 5.5H11" />',
    unplug:
      '<path d="m19 5 3-3" />\n  <path d="m2 22 3-3" />\n  <path d="M6.3 20.3a2.4 2.4 0 0 0 3.4 0L12 18l-6-6-2.3 2.3a2.4 2.4 0 0 0 0 3.4Z" />\n  <path d="M7.5 13.5 10 11" />\n  <path d="M10.5 16.5 13 14" />\n  <path d="m12 6 6 6 2.3-2.3a2.4 2.4 0 0 0 0-3.4l-2.6-2.6a2.4 2.4 0 0 0-3.4 0Z" />',
    upload:
      '<path d="M12 3v12" />\n  <path d="m17 8-5-5-5 5" />\n  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />',
    'user-check':
      '<path d="m16 11 2 2 4-4" />\n  <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />\n  <circle cx="9" cy="7" r="4" />',
    'user-plus':
      '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />\n  <circle cx="9" cy="7" r="4" />\n  <line x1="19" x2="19" y1="8" y2="14" />\n  <line x1="22" x2="16" y1="11" y2="11" />',
    'user-round': '<circle cx="12" cy="8" r="5" />\n  <path d="M20 21a8 8 0 0 0-16 0" />',
    'user-round-check':
      '<path d="M2 21a8 8 0 0 1 13.292-6" />\n  <circle cx="10" cy="8" r="5" />\n  <path d="m16 19 2 2 4-4" />',
    'user-round-cog':
      '<path d="m14.305 19.53.923-.382" />\n  <path d="m15.228 16.852-.923-.383" />\n  <path d="m16.852 15.228-.383-.923" />\n  <path d="m16.852 20.772-.383.924" />\n  <path d="m19.148 15.228.383-.923" />\n  <path d="m19.53 21.696-.382-.924" />\n  <path d="M2 21a8 8 0 0 1 10.434-7.62" />\n  <path d="m20.772 16.852.924-.383" />\n  <path d="m20.772 19.148.924.383" />\n  <circle cx="10" cy="8" r="5" />\n  <circle cx="18" cy="18" r="3" />',
    'user-round-minus':
      '<path d="M2 21a8 8 0 0 1 13.292-6" />\n  <circle cx="10" cy="8" r="5" />\n  <path d="M22 19h-6" />',
    'user-round-plus':
      '<path d="M2 21a8 8 0 0 1 13.292-6" />\n  <circle cx="10" cy="8" r="5" />\n  <path d="M19 16v6" />\n  <path d="M22 19h-6" />',
    'user-round-search':
      '<circle cx="10" cy="8" r="5" />\n  <path d="M2 21a8 8 0 0 1 10.434-7.62" />\n  <circle cx="18" cy="18" r="3" />\n  <path d="m22 22-1.9-1.9" />',
    'user-round-x':
      '<path d="m16.5 16.5 5 5" />\n  <path d="M2 21a8 8 0 0 1 11.531-7.18" />\n  <path d="m21.5 16.5-5 5" />\n  <circle cx="10" cy="8" r="5" />',
    'user-x':
      '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />\n  <circle cx="9" cy="7" r="4" />\n  <line x1="17" x2="22" y1="8" y2="13" />\n  <line x1="22" x2="17" y1="8" y2="13" />',
    users:
      '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" />\n  <path d="M16 3.128a4 4 0 0 1 0 7.744" />\n  <path d="M22 21v-2a4 4 0 0 0-3-3.87" />\n  <circle cx="9" cy="7" r="4" />',
    'users-round':
      '<path d="M18 21a8 8 0 0 0-16 0" />\n  <circle cx="10" cy="8" r="5" />\n  <path d="M22 20c0-3.37-2-6.5-4-8a5 5 0 0 0-.45-8.3" />',
    wallet:
      '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1" />\n  <path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4" />',
    'wallet-cards':
      '<path d="M3 11h3.75a2 2 0 0 1 1.6.8l.45.6a4 4 0 0 0 6.4 0l.45-.6a2 2 0 0 1 1.6-.8H21" />\n  <path d="M3 7h18" />\n  <rect x="3" y="3" width="18" height="18" rx="2" />',
    'wallet-minimal':
      '<path d="M17 14h.01" />\n  <path d="M7 7h12a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14" />',
    wifi: '<path d="M12 20h.01" />\n  <path d="M2 8.82a15 15 0 0 1 20 0" />\n  <path d="M5 12.859a10 10 0 0 1 14 0" />\n  <path d="M8.5 16.429a5 5 0 0 1 7 0" />',
    workflow:
      '<rect width="8" height="8" x="3" y="3" rx="2" />\n  <path d="M7 11v4a2 2 0 0 0 2 2h4" />\n  <rect width="8" height="8" x="13" y="13" rx="2" />',
    wrench:
      '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.106-3.105c.32-.322.863-.22.983.218a6 6 0 0 1-8.259 7.057l-7.91 7.91a1 1 0 0 1-2.999-3l7.91-7.91a6 6 0 0 1 7.057-8.259c.438.12.54.662.219.984z" />',
    x: '<path d="M18 6 6 18" />\n  <path d="m6 6 12 12" />',
    zap: '<path d="M15.914 4a1.5 1.5 0 0 0-2.474-1.561l-9 9A1.5 1.5 0 0 0 5.5 14h4.002a.5.5 0 0 1 .471.666L8.086 20a1.5 1.5 0 0 0 2.475 1.56l9-9A1.5 1.5 0 0 0 18.5 10h-3.997a.5.5 0 0 1-.472-.667z" />',
  },
  initialCatalog = [
    {
      id: 'ct-1',
      title: 'تانل VIP',
      badge: 'پرفروش‌ترین',
      color: 'crimson',
      description:
        'طراحی‌شده روی تانل اختصاصی ایران به آلمان و هلند با پورت 10 گیگابیت. ایده‌آل برای استریم 4K، تماس تصویری بدون قطعی و عبور هوشمند از محدودیت‌ها روی تمام اپراتورها.',
      features: [
        'پروتکل VLESS Reality',
        'پورت 10 گیگابیت اختصاصی',
        'پینگ زیر 40 میلی‌ثانیه',
        'ضد اختلال تمام اپراتورها',
      ],
      rules: [
        'استفاده از تورنت (BitTorrent)، دانلود فایل‌های کپی‌رایت و هرگونه حمله DDoS اکیداً ممنوع بوده و منجر به مسدودی خودکار اکانت می‌شود.',
        'رعایت سقف تعداد کاربر همزمان درج‌شده در پلن الزامی است؛ سیستم کنترل هوشمند در صورت اتصال بیش از حد، اتصال اضافی را محدود می‌کند.',
        'گارانتی بازگشت وجه تا 24 ساعت پس از خرید در صورت بروز اختلال فنی از سمت سرور و عدم رفع توسط پشتیبانی برقرار است.',
        'هیچ‌گونه لاگ از فعالیت و ترافیک کاربران ذخیره نمی‌شود (سیاست No-Log 100%).',
        'پس از اتمام اعتبار، سرویس به مدت 72 ساعت جهت تمدید حفظ شده و پس از آن به‌صورت خودکار حذف می‌گردد.',
      ],
      techNotes: [
        'تحویل لینک اشتراک (Subscription) و کد QR بلافاصله پس از تأیید مالی به‌صورت خودکار انجام می‌شود.',
        'کلاینت‌های پیشنهادی: v2rayNG و Hiddify برای اندروید و ویندوز، Streisand و FoXray برای آیفون (iOS).',
        'به‌روزرسانی نودها از طریق دکمه Update Subscription بدون نیاز به دریافت لینک جدید انجام می‌گیرد.',
        'پشتیبانی فنی 24 ساعته در 7 روز هفته از طریق تیکت و تلگرام اختصاصی فعال است.',
      ],
      importantNotice:
        'هشدار مهم: استفاده از سرویس صرفاً برای مصارف قانونی و شخصی مجاز است. با تکمیل خرید، تمامی قوانین دیتاسنتر و شرایط استفاده فونیکس وریفای را می‌پذیرید.',
      faqs: [
        {
          q: 'آیا این کانفیگ روی همراه اول، ایرانسل و اینترنت خانگی کار می‌کند؟',
          a: 'بله، تانل اختصاصی VIP روی تمامی اپراتورهای موبایل و اینترنت ثابت بدون افت سرعت بهینه‌سازی شده است.',
        },
        {
          q: 'در صورت تمام شدن حجم قبل از 30 روز چه اتفاقی می‌افتد؟',
          a: 'می‌توانید از بخش «تمدید کانفیگ» در میز کار، حجم و زمان سرویس خود را به‌صورت آنی تمدید کنید.',
        },
      ],
      active: true,
      plans: [
        {
          id: 'cp-11',
          name: 'VIP 50 گیگابایت',
          days: 30,
          capacity: '50GB | 2 کاربر',
          totalGb: 50,
          price: 185000,
          oldPrice: 220000,
          tag: '',
        },
        {
          id: 'cp-12',
          name: 'VIP 100 گیگابایت',
          days: 30,
          capacity: '100GB | 3 کاربر',
          totalGb: 100,
          price: 295000,
          oldPrice: 350000,
          tag: 'پیشنهاد ویژه',
        },
        {
          id: 'cp-13',
          name: 'VIP 250 گیگابایت',
          days: 60,
          capacity: '250GB | 4 کاربر',
          totalGb: 250,
          price: 640000,
          oldPrice: 750000,
          tag: '',
        },
      ],
      kind: 'config',
    },
    {
      id: 'ct-2',
      title: 'پرسرعت استاندارد',
      badge: 'اقتصادی و پایدار',
      color: 'cyan',
      description:
        'دسترسی همزمان به 4 لوکیشن اروپایی (آلمان، فنلاند، هلند، فرانسه) با لینک اشتراک هوشمند (Subscription). مناسب استفاده روزمره، وب‌گردی و دانلود با قیمت اقتصادی.',
      features: ['لینک اشتراک هوشمند', '4 لوکیشن اروپایی', 'پروتکل VLESS + Trojan', 'تحویل آنی خودکار'],
      rules: [
        'استفاده از تورنت، اسکن پورت و فعالیت‌های غیرقانونی در دیتاسنترهای اروپایی ممنوع است.',
        'سیاست مصرف منصفانه برای جلوگیری از اشباع پورت روی سرورهای اشتراکی اعمال می‌شود.',
        'امکان تغییر لوکیشن به‌صورت نامحدود از داخل لیست سرورهای لینک اشتراک وجود دارد.',
        'مهلت تمدید پس از انقضای سرویس 72 ساعت بوده و پس از آن کانفیگ از نود پاک می‌شود.',
      ],
      techNotes: [
        'شامل 4 نود همزمان (آلمان، فنلاند، هلند، فرانسه) در یک لینک اشتراک واحد.',
        'سازگار با تمامی نسخه‌های v2rayNG، Hiddify، V2Box و Nekoray.',
        'تحویل آنی زیر 3 ثانیه پس از پرداخت و نمایش فوری QR Code در پنل کاربری.',
      ],
      importantNotice:
        'نکته مهم: جهت دریافت بهترین سرعت، پس از اضافه کردن لینک اشتراک، تست پینگ (Real Delay) بگیرید و کمترین پینگ را انتخاب کنید.',
      faqs: [
        {
          q: 'تفاوت این سرویس با نوع VIP چیست؟',
          a: 'سرویس استاندارد اقتصادی‌تر است و 4 لوکیشن مستقیم اروپایی دارد؛ سرویس VIP علاوه بر آن دارای تانل اختصاصی با پینگ پایین‌تر است.',
        },
      ],
      active: true,
      plans: [
        {
          id: 'cp-21',
          name: 'استاندارد 30 گیگ',
          days: 30,
          capacity: '30GB | 1 کاربر',
          totalGb: 30,
          price: 110000,
          oldPrice: 0,
          tag: '',
        },
        {
          id: 'cp-22',
          name: 'استاندارد 70 گیگ',
          days: 30,
          capacity: '70GB | 2 کاربر',
          totalGb: 70,
          price: 190000,
          oldPrice: 230000,
          tag: 'پیشنهاد ویژه',
        },
        {
          id: 'cp-23',
          name: 'استاندارد 150 گیگ',
          days: 60,
          capacity: '150GB | 3 کاربر',
          totalGb: 150,
          price: 370000,
          oldPrice: 0,
          tag: '',
        },
      ],
      kind: 'config',
    },
    {
      id: 'ct-3',
      title: 'آی‌پی ثابت ترید و بازی',
      badge: 'آی‌پی ثابت تمیز',
      color: 'violet',
      description:
        'سرور اختصاصی با آی‌پی ثابت تمیز (Clean Static IP) بدون بلاک‌لیست؛ مخصوص صرافی‌های ارز دیجیتال، بایننس، ترید و گیمرهایی که به پینگ ثابت و صفر پکت‌لاس نیاز دارند.',
      features: ['آی‌پی ثابت اختصاصی', 'مناسب ترید و صرافی', 'پکت‌لاس صفر درصد', 'لوکیشن ترکیه و آلمان'],
      rules: [
        'آی‌پی این سرویس در طول دوره اشتراک و پس از تمدید به‌موقع به هیچ عنوان تغییر نمی‌کند.',
        'استفاده همزمان بیش از سقف مجاز پلن باعث اختلال در ثبات نشست صرافی می‌شود و مجاز نیست.',
        'برای جلوگیری از تغییر آی‌پی، حداکثر 24 ساعت قبل از انقضا نسبت به تمدید اقدام فرمایید.',
        'ممنوعیت کامل تورنت و فعالیت‌های اسپم جهت حفظ سلامت و تمیز بودن آی‌پی (Zero Fraud Score).',
      ],
      techNotes: [
        'امتیاز تقلب (Fraud Score) آی‌پی زیر 5% و کاملاً تمیز برای صرافی‌های بین‌المللی.',
        'مجهز به Kill-Switch پیشنهادی در کلاینت‌های Hiddify و v2rayN جهت امنیت کامل ترید.',
        'پینگ ثابت و پایدار برای بازی‌های آنلاین رقابتی بدون نوسان (Jitter).',
      ],
      importantNotice:
        'هشدار تریدرها: حتماً قبل از ورود به صرافی، آی‌پی خود را در سایت‌های بررسی IP چک کنید و قبل از انقضا سرویس را تمدید نمایید.',
      faqs: [
        {
          q: 'اگر سرویس را تمدید کنم آی‌پی من ثابت می‌ماند؟',
          a: 'بله، در صورت تمدید قبل از پایان مهلت 72 ساعته، دقیقاً همان آی‌پی ثابت قبلی حفظ خواهد شد.',
        },
      ],
      active: true,
      plans: [
        {
          id: 'cp-31',
          name: 'ترید و گیم 40 گیگ',
          days: 30,
          capacity: '40GB | 1 کاربر',
          totalGb: 40,
          price: 240000,
          oldPrice: 0,
          tag: '',
        },
        {
          id: 'cp-32',
          name: 'ترید پرو 90 گیگ',
          days: 30,
          capacity: '90GB | 2 کاربر',
          totalGb: 90,
          price: 390000,
          oldPrice: 450000,
          tag: 'پیشنهاد ویژه',
        },
        {
          id: 'cp-33',
          name: 'ترید سه‌ماهه 200 گیگ',
          days: 90,
          capacity: '200GB | 2 کاربر',
          totalGb: 200,
          price: 980000,
          oldPrice: 1150000,
          tag: '',
        },
      ],
      kind: 'config',
    },
    {
      id: 'pt-1',
      title: 'نمایندگی اختصاصی',
      badge: 'مخصوص فروشندگان',
      color: 'cyan',
      description:
        'پنل آماده فروش برای نمایندگان با ساب‌دامین اختصاصی، گواهی SSL، امکان ساخت نامحدود کانفیگ و مدیریت دقیق حجم و زمان هر مشتری بدون نیاز به دانش فنی سرور.',
      features: [
        'هسته Marzban / 3x-UI',
        'ساب‌دامین و SSL رایگان',
        'مدیریت آنی کاربران',
        'پشتیبانی 24 ساعته نود',
      ],
      rules: [
        'مسئولیت رعایت قوانین دیتاسنتر (ممنوعیت تورنت، فیشینگ و DDoS) توسط زیرمجموعه‌ها بر عهده نماینده است.',
        'سقف مصرف ترافیک بر اساس حجم خریداری‌شده محاسبه می‌شود و پس از اتمام حجم، نیاز به شارژ مجدد دارد.',
        'تضمین آپتایم 99.9% (SLA) روی تمامی نودهای متصل به پنل نمایندگی.',
        'مهلت تمدید پنل پس از اتمام تاریخ انقضا 72 ساعت بوده و پس از آن دیتابیس پنل آرشیو و غیرفعال می‌شود.',
      ],
      techNotes: [
        'تحویل آنی آدرس پنل با SSL اختصاصی، نام کاربری ادمین و رمز عبور بلافاصله پس از پرداخت.',
        'بکاپ‌گیری خودکار روزانه از دیتابیس کاربران پنل جهت جلوگیری از هرگونه از دست رفتن اطلاعات.',
        'امکان ساخت کانفیگ‌های VLESS Reality، VMess و Trojan با لینک اشتراک برند اختصاصی شما.',
      ],
      importantNotice:
        'نکته مهم برای نمایندگان: لطفاً رمز عبور پیش‌فرض پنل را پس از اولین ورود تغییر دهید و پیش از اتمام حجم ترافیک نسبت به تمدید اقدام کنید.',
      faqs: [
        {
          q: 'آیا برای مدیریت این پنل نیاز به دانش لینوکس دارم؟',
          a: 'خیر، تمامی مراحل نصب، SSL و نگهداری سرور بر عهده تیم فنی فونیکس وریفای است و شما فقط از محیط گرافیکی فارسی/انگلیسی پنل استفاده می‌کنید.',
        },
        {
          q: 'آیا می‌توانم در آینده حجم پنل را افزایش دهم؟',
          a: 'بله، از بخش «تمدید پنل» می‌توانید در هر لحظه ترافیک و زمان پنل خود را ارتقا دهید.',
        },
      ],
      active: true,
      plans: [
        {
          id: 'pp-11',
          name: 'نمایندگی 500 گیگ',
          days: 30,
          capacity: '500GB | 50 اکانت',
          totalGb: 500,
          price: 950000,
          oldPrice: 1100000,
          tag: '',
        },
        {
          id: 'pp-12',
          name: 'نمایندگی 1 ترابایت',
          days: 30,
          capacity: '1000GB | 120 اکانت',
          totalGb: 1000,
          price: 1690000,
          oldPrice: 1950000,
          tag: 'پیشنهاد ویژه',
        },
        {
          id: 'pp-13',
          name: 'نمایندگی 2 ترابایت',
          days: 60,
          capacity: '2000GB | 250 اکانت',
          totalGb: 2000,
          price: 3150000,
          oldPrice: 0,
          tag: '',
        },
      ],
      kind: 'panel',
    },
    {
      id: 'pt-2',
      title: 'نود اختصاصی سازمانی',
      badge: 'اختصاصی سازمانی',
      color: 'emerald',
      description:
        'سرور و نود کاملاً ایزوله با منابع CPU و RAM اختصاصی برای تیم‌های بزرگ و فروشندگان عمده. حداکثر پایداری در ساعات پیک مصرف با دسترسی روت یا ادمین کامل.',
      features: ['نود 100% اختصاصی', 'ترافیک پرظرفیت', 'بکاپ خودکار روزانه', 'آی‌پی اختصاصی تمیز'],
      rules: [
        'منابع CPU، RAM و آی‌پی این نود 100% اختصاصی بوده و با هیچ نماینده دیگری به اشتراک گذاشته نمی‌شود.',
        'رعایت قوانین دیتاسنتر مبدا (هتزنر/او‌وی‌اچ/دیجیتال‌اوشن) الزامی است و گزارش Abuse باید ظرف 12 ساعت برطرف شود.',
        'پشتیبانی VIP اختصاصی و مانیتورینگ 24/7 سلامت نود با تضمین آپتایم 99.95%.',
        'مهلت تمدید نود اختصاصی 72 ساعت پس از سررسید بوده و پس از آن سرور آزادسازی می‌شود.',
      ],
      techNotes: [
        'نصب و پیکربندی کامل هسته Marzban یا 3x-UI به همراه بکاپ خودکار تلگرامی.',
        'پورت شبکه 1 تا 10 گیگابیت اختصاصی بدون محدودیت سرعت در ساعات اوج مصرف.',
        'امکان اتصال چندین نود کمکی (Multi-Node) به پنل مرکزی در آینده.',
      ],
      importantNotice:
        'هشدار مهم: در سرورهای اختصاصی، مسئولیت حفظ امنیت کلیدهای دسترسی و بکاپ‌گیری ثانویه در صورت دریافت دسترسی Root بر عهده خریدار است.',
      faqs: [
        {
          q: 'زمان تحویل نود اختصاصی چقدر است؟',
          a: 'کانفیگ اولیه به‌صورت خودکار ظرف چند دقیقه آماده شده و اطلاعات کامل پنل در بخش «تمدید پنل» شما نمایش داده می‌شود.',
        },
      ],
      active: true,
      plans: [
        {
          id: 'pp-21',
          name: 'نود اختصاصی 3 ترابایت',
          days: 30,
          capacity: '3000GB | 400 اکانت',
          totalGb: 3000,
          price: 4200000,
          oldPrice: 0,
          tag: '',
        },
        {
          id: 'pp-22',
          name: 'نود اختصاصی 5 ترابایت',
          days: 30,
          capacity: '5000GB | نامحدود',
          totalGb: 5000,
          price: 6400000,
          oldPrice: 7200000,
          tag: 'پیشنهاد ویژه',
        },
        {
          id: 'pp-23',
          name: 'کلاستر 10 ترابایت',
          days: 60,
          capacity: '10000GB | نامحدود',
          totalGb: 10000,
          price: 11800000,
          oldPrice: 0,
          tag: '',
        },
      ],
      kind: 'panel',
    },
    {
      id: 'pt-3',
      title: 'پنل خودکار API',
      badge: 'تمام‌خودکار API',
      color: 'amber',
      description:
        'پنل نسل جدید مجهز به REST API و وب‌هوک مستقیم برای اتصال به ربات تلگرام و سایت فروشگاهی شما. صدور آنی، تمدید خودکار و گزارش‌گیری لحظه‌ای.',
      features: ['وب‌هوک و REST API', 'اتصال مستقیم به ربات', 'صدور QR و لینک آنی', 'مناسب مقیاس بزرگ'],
      rules: [
        'محدودیت نرخ درخواست (Rate Limit) تا 300 درخواست در دقیقه جهت حفظ پایداری API اعمال می‌شود.',
        'حفظ محرمانگی API Token بر عهده توسعه‌دهنده یا مدیر ربات است؛ در صورت افشا فوراً توکن را ریست کنید.',
        'تمامی قوانین عمومی شبکه و ممنوعیت استفاده غیرمجاز برای کاربران ایجادشده از طریق API نیز برقرار است.',
      ],
      techNotes: [
        'ارائه مستندات کامل Swagger/OpenAPI برای اتصال سریع به ربات‌های پایتون، Node.js و PHP.',
        'ارسال خودکار وب‌هوک هنگام نزدیک شدن به پایان حجم یا تاریخ انقضای هر کاربر.',
        'تحویل فوری Token و Endpoint اختصاصی بلافاصله پس از خرید.',
      ],
      importantNotice:
        'نکته فنی: قبل از اتصال ربات در محیط عملیاتی، حتماً از کلید تست و وب‌هوک جهت اطمینان از صحت دریافت پاسخ JSON استفاده کنید.',
      faqs: [
        {
          q: 'آیا با ربات‌های آماده فروشگاهی تلگرام سازگار است؟',
          a: 'بله، این پنل با استاندارد REST API مرزبان سازگار بوده و به اکثر ربات‌های فروشگاهی متصل می‌شود.',
        },
      ],
      active: true,
      plans: [
        {
          id: 'pp-31',
          name: 'پنل API استارتر',
          days: 30,
          capacity: '1000GB | API کامل',
          totalGb: 1000,
          price: 1950000,
          oldPrice: 0,
          tag: '',
        },
        {
          id: 'pp-32',
          name: 'پنل API بیزنس',
          days: 30,
          capacity: '2500GB | 2 نود متصل',
          totalGb: 2500,
          price: 3650000,
          oldPrice: 4100000,
          tag: 'پیشنهاد ویژه',
        },
        {
          id: 'pp-33',
          name: 'پنل API اینترپرایز',
          days: 60,
          capacity: '6000GB | مولتی‌نود',
          totalGb: 6000,
          price: 7900000,
          oldPrice: 0,
          tag: '',
        },
      ],
      kind: 'panel',
    },
  ],
  initialUsers = [
    {
      id: 'u-admin',
      fullName: 'مدیر ارشد فونیکس',
      username: 'admin',
      contact: '@admin_demo',
      role: 'admin',
      status: 'approved',
      createdAt: '1405/09/01',
      wallet: 0,
      note: '',
      salt: 'f7e44a81dc05afa09807210c0433e7824d58',
      hash: '80122425f871301c2bf2d2e53eb4821debf8dc6909fd6cb3ba31d908be6ff073',
    },
    {
      id: 'u-ali',
      fullName: 'علی رضایی',
      username: 'ali_vip',
      contact: '@ali_vip_demo',
      role: 'user',
      status: 'approved',
      createdAt: '1405/09/05',
      wallet: 5200000,
      note: '',
      salt: '72becaa3d572782e61a10ce3919c7c25ae41',
      hash: '6942d66f04c13d3953dfaa66fbb13f6f8655807dce08465b60fa8de2033fc315',
    },
    {
      id: 'u-reza',
      fullName: 'رضا کاظمی',
      username: 'reza_pro',
      contact: '@reza_pro_demo',
      role: 'user',
      status: 'approved',
      createdAt: '1405/09/08',
      wallet: 840000,
      note: '',
      salt: '5e50fed5dd274657db434aa3a8a200e4c456',
      hash: '4e4411104073950e02c7d87d89acf5df06134d9f721abce9ef01610f35331cb2',
    },
    {
      id: 'u-sara',
      fullName: 'سارا محمدی',
      username: 'sara_new',
      contact: '@sara_new_demo',
      role: 'user',
      status: 'pending',
      createdAt: 'امروز - 18:10',
      wallet: 0,
      note: '',
      salt: '2569807e8d60a1bd624414e78fa33b26e7dc',
      hash: '1f28d2fe490a09398a7141a37b34ab0825ab03a2684441750fc85b494c5a0109',
    },
    {
      id: 'u-mahdi',
      fullName: 'مهدی کریمی',
      username: 'mahdi_k',
      contact: '@mahdi_k_demo',
      role: 'user',
      status: 'pending',
      createdAt: 'امروز - 19:25',
      wallet: 0,
      note: '',
      salt: 'accb46a9f9852ec7e1fbfe604d3ee678757a',
      hash: '6b7e21e396bc8d4353ab81056a59f64b43cc4ffcdc61def7ddaaa1a9fad21bc4',
    },
    {
      id: 'u-niloofar',
      fullName: 'نیلوفر راد',
      username: 'niloofar_r',
      contact: '@niloofar_r_demo',
      role: 'user',
      status: 'pending',
      createdAt: 'امروز - 20:05',
      wallet: 0,
      note: '',
      salt: 'e62f9b309634f6cdbe72277c651ff299b7b7',
      hash: 'f2ea1264a8d703a9909023e486c5fdd5033d75e8d355311508b619215773cd80',
    },
    {
      id: 'u-blk',
      fullName: 'کاربر مسدودشده',
      username: 'blocked_u',
      contact: '@blocked_u_demo',
      role: 'user',
      status: 'rejected',
      createdAt: '1405/09/02',
      wallet: 0,
      note: '',
      salt: '747345f1611184276ec9c19405f4625cad17',
      hash: 'd0c0f1716455ba8898e39363c594f3f4dbb5b83e786f5df9d9f1927c5c5dec4d',
    },
  ];
