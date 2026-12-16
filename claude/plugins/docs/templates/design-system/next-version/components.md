# Components

> **Starter.** Every item in this file is a starter item. Keep, change or delete each one before v1 is approved.

One numbered section per shared component. A part that nearly fits is extended with its section, never copied (UX-2). Each section has the same five lines. The Source paths are placeholders: replace them with the real export path or file.

## 1. Page header

- **Used for:** the headline that says where you are, with an optional line below it and the page's one primary action.
- **Looks:** a large title with a quiet line below it. The primary action sits at the end of the title row.
- **Source:** `src/ui/page-header`
- **Rules:** UX-3, UX-4, UX-17.
- **Guard:** none yet.

## 2. Top menu and breadcrumbs

- **Used for:** moving between the main areas, and showing the path back up. Every page below a main area also shows the trail with one Back link as its first item, which goes up one level. The page has no second Back button.
- **Looks:** a row of the main areas, with the current one marked. A quiet trail of links shows the path back up. On a narrow screen the trail wraps at any point and never scrolls sideways.
- **Source:** `src/ui/top-menu`
- **Rules:** UX-1, UX-3, UX-16, UX-17, UX-74.
- **Guard:** none yet.

## 3. Tabs

- **Used for:** switching between views of the same thing. A tab never starts work. Tabs keep their panels mounted, so a tab keeps its state when the user comes back.
- **Looks:** a row of labels over one panel. The chosen tab is underlined and bold, so colour is not the only sign.
- **Source:** `src/ui/tabs`
- **Rules:** UX-1, UX-8, UX-17.
- **Guard:** none yet.

## 4. Wizard

- **Used for:** a guided flow with a step bar on top, only the current step, and Back and the primary action at the bottom. A wizard that changes something ends with three steps, in order: Review, then the work (its own verb in the "-ing" form), then Done (UX-30). Review shows what will happen in numbers and words, and the line "Nothing has changed yet." Earlier steps stay reachable, and Review counts again after a change. Its one primary is named by the work and its count. The work step shows live progress and has no Back. Done shows what really happened, never the plan, and its one primary is the next action. A job under about a second opens Done at once. A stopped or failed job still ends at Done and says what was done and what is left. A step that only reads before Review is named by what it reads ("Reading files"), never "Checking".
- **Looks:** a step bar on top, one step in the middle, and Back and the primary action at the bottom.
- **Source:** `src/ui/wizard`
- **Rules:** UX-5, UX-4, UX-24, UX-30, UX-35.
- **Guard:** none yet.

## 5. Sticky action bar

- **Used for:** keeping the primary action in reach on a long page or a small screen. Its reason line sits above the buttons.
- **Looks:** a bar fixed to the bottom edge with a quiet reason line above the buttons. It has a soft shadow.
- **Source:** `src/ui/action-bar`
- **Rules:** UX-4, UX-14, UX-16, UX-42.
- **Guard:** none yet.

## 6. Action rows

- **Used for:** a list where each row has a name, a short line of facts and its own action.
- **Looks:** a plain row with a name, a quiet line of facts and one button at the end.
- **Source:** `src/ui/action-row`
- **Rules:** UX-8, UX-25, UX-16.
- **Guard:** none yet.

## 7. Buttons

- **Used for:** every action. Primary, secondary and quiet styles. A running button is not pressable and says it is running.
- **Looks:** a filled primary, an outlined secondary and a text-only quiet button, all with a clear focus ring.
- **Source:** `src/ui/button`
- **Rules:** UX-4, UX-8, UX-13, UX-16.
- **Guard:** none yet.

## 8. Card, card grid and facts list

- **Used for:** a boxed section; the grid that lays cards out; and a short list of name and value pairs inside a card. The facts list also has a grid form, the fact grid: the name and value pairs of a thing's own page, as a description list (`dl`) in two equal columns, and in one column under 30 rem. A name sits above its value, in the order of the page. Use it to show facts; use the facts list when a review must read one fact to a line, and a table to compare many alike rows.
- **Looks:** a boxed section with rounded corners and a soft edge. Cards sit in an even grid. The facts list has the name above its value. In the grid form a quiet bar marks each fact.
- **Source:** `src/ui/card`
- **Rules:** UX-10, UX-1, UX-15, UX-37.
- **Guard:** none yet.

## 9. Dialog and sheet

- **Used for:** one overlay component with three forms, chosen by screen width and by purpose (UX-43). On a small screen it is a bottom sheet. On a wider screen it is a centred dialog when it changes data, or an anchored popover when it only changes the view. The one question card that asks first (Cancel left, the action right) is the dialog form (UX-9).
- **Looks:** a panel over a dimmed page, with a title and close button on top, a body in the middle and the buttons at the bottom. On a small screen it rises from the bottom edge.
- **Source:** `src/ui/dialog`
- **Rules:** UX-9, UX-17, UX-16, UX-35, UX-43, UX-44, UX-45, UX-46, UX-47, UX-48.
- **Guard:** none yet.

### Forms

| Form | When | Behaviour |
|---|---|---|
| Bottom sheet | Below `--ds-bp-sm` (600px), for both purposes | Slides up from the bottom edge. Full width. The page behind is dimmed. |
| Dialog | At `--ds-bp-sm` and wider, when it changes data (a question, a form, a confirm) | Centred. The page behind is dimmed. It is modal. |
| Popover | At `--ds-bp-sm` and wider, when it only changes the view (a filter, a sort, a display choice) | Anchored to its opener. No dimming. It closes on a click outside. |

A small-screen popover is a bottom sheet, so a thumb always reaches it. One component renders all three; a screen never builds its own overlay (UX-2).

### Anatomy

1. **Handle.** A short bar at the top edge of a bottom sheet that can be dragged down to close it. A dialog and a popover have none. A sheet without a drag has none either. The handle is decoration: the close button is the real control (UX-17).
2. **Header.** The title (a section title, one line) and a close button (at least `--ds-target-min` square, labelled "Close"). The title is what the overlay is named by.
3. **Body.** The content. It is the only part that scrolls. The header and footer stay in view.
4. **Footer.** The one primary action on the right, and Cancel on the left (UX-4, UX-24). A view-only popover has no footer: its choices apply at once, and the close button ends it.

### Sizes

| Size | Width | Use |
|---|---|---|
| Sheet | the full screen width, at most 90% of the screen height | small screens |
| Small dialog | `28rem` | a question with a short line |
| Medium dialog | `40rem` | a form |
| Popover | the width of its content, at most `20rem` | a few view choices |

The body scrolls when the content is taller than the space. The overlay never grows past the screen (UX-16).

### Tokens

- Surface: `--ds-color-surface`. Dimmed page: a `--ds-color-text` layer at a low opacity. Edge: `--ds-color-divider` and `--ds-hairline`.
- Corners: `--ds-radius-3`. Shadow: `--ds-shadow-3`.
- Gaps: `--ds-space-4` inside the header, body and footer; `--ds-space-3` between footer buttons.
- Z-order: `--ds-z-overlay` for the dimmed page, `--ds-z-dialog` for the overlay, `--ds-z-menu` for a popover.
- Motion: `--ds-duration-slow` for a sheet, `--ds-duration-base` for a dialog or popover, with `--ds-ease`.
- Focus ring: `--ds-focus-width`, `--ds-focus-offset`, `--ds-color-focus`.

### Behaviour

- **Focus trap.** While a modal form is open, Tab and Shift+Tab move only between controls inside it. The page behind is inert.
- **Escape closes.** Escape closes every form and counts as Cancel. A form with unsaved input asks first.
- **Focus in and out.** On open, focus goes to the safe choice: the first field of a form, or Cancel in a question. On close, focus returns to the opener (UX-35). If the opener is gone, focus goes to the page's heading.
- **Scroll lock.** While a modal form is open, the page behind does not scroll, and it does not jump when the lock starts or ends. A popover does not lock.
- **Outside click.** A click on the dimmed page closes a popover. It closes a sheet or dialog only when nothing is entered.
- **Motion.** A sheet slides up and a dialog fades in, both short (UX-36). Under `prefers-reduced-motion` the overlay appears and goes at once (UX-17).

### Accessibility

- The overlay has `role="dialog"`. A question that needs an answer before anything else uses `role="alertdialog"`.
- A modal form has `aria-modal="true"`. A popover is not modal and does not set it.
- It is labelled by its title (`aria-labelledby`). A line of explanation is its description (`aria-describedby`).
- The close button has a text name. The handle is hidden from assistive technology.
- Contrast and the focus ring follow UX-17 in every theme.

### When not to use it

- To tell the user something: use a message or the banner (component 18).
- For a guided flow of steps: use a wizard (component 4).
- For content the page needs to work: put it on the page (UX-14). An overlay is for a short, focused task.
- For a long form or a task of several steps: use a page.
- For a list of actions at the end of a card: use buttons in the card (UX-37).
- For one more overlay on top of an overlay: change the first one instead. Never stack them.

## 10. Pager

- **Used for:** moving through a long list. A preview ends with "See all N". The pager takes a noun ("Files 1-24 of 32").
- **Looks:** a small bar with Back and Next, and a line that names what is shown and how many there are.
- **Source:** `src/ui/pager`
- **Rules:** UX-11, UX-7.
- **Guard:** none yet.

## 11. List toolbar

- **Used for:** search, filters, the count, and the grid or list toggle above a list. The filter bar extends it: the search field, a Filter button that shows its active count, and a labelled Sort that is always visible. Active filters show as chips, with Clear all after them. The filters themselves open in a sheet (component 9) that ends with a primary "Show N items". The bar is not sticky.
- **Looks:** one row above a list with a search field, the filter button, the count and the view toggle.
- **Source:** `src/ui/list-toolbar`
- **Rules:** UX-7, UX-11, UX-16.
- **Guard:** none yet.

## 12. Segmented choices and filter chips

- **Used for:** picking one of a few views (segmented), or turning filters on and off (chips). Choice chips are the radio form: one answer from 2 to 5 short answers (one to four words) that sit side by side, as a real radio group. Use them for an answer with nothing else on its row. An answer with a detail, six answers or more, a setting saved at once, or several answers at once use other parts (components 13 and 14, UX-22).
- **Looks:** a row of joined buttons with one chosen (segmented), or small round-ended chips that show on or off. A choice chip is a small bordered box with a radio dot and the words on one line. The field's name sits above the row. Chips wrap between chips, never inside one.
- **Source:** `src/ui/segmented`
- **Rules:** UX-8, UX-17, UX-22, UX-71.
- **Guard:** none yet.

## 13. One-choice list

- **Used for:** picking one answer from rows (up to 6) or a drop-down (7 or more). A multi-choice list starts with Select all N and Clear.
- **Looks:** rows with a round mark where one is chosen, or a drop-down when there are many.
- **Source:** `src/ui/choice-list`
- **Rules:** UX-12, UX-22, UX-7.
- **Guard:** none yet.

## 14. Form field family

- **Used for:** a field (name, help, box, error), a toggle (saved at once) and a check box (waits for Save). Boxes come in three widths.
- **Looks:** a name above a box, a help line below it and an error line in the Problem tone when needed.
- **Source:** `src/ui/field`
- **Rules:** UX-20, UX-21, UX-22, UX-23, UX-24.
- **Guard:** none yet.

## 15. Tables and list rows

- **Used for:** a table to compare three or more facts; rows for everything else. Rows fold to two lines on a phone. Column heads sort. A row list is a list of rows that each open a page of their own: a title, a value under it and an end word. The row looks like a row and the end word like a link word, never like a button (UX-8). A long value wraps inside the row. A row with its own command is an action row (component 6) or a problem row (component 46).
- **Looks:** a plain grid with light lines and a bold head row. On a phone each row folds to two lines.
- **Source:** `src/ui/table`
- **Rules:** UX-25, UX-8, UX-16, UX-17, UX-18, UX-39.
- **Guard:** none yet.

## 16. Progress bar

- **Used for:** a wait. Filled when the total is known, animated when it is not. It always names what is happening.
- **Looks:** a thin bar that fills from the start, with a line of text that names the work.
- **Source:** `src/ui/progress`
- **Rules:** UX-29, UX-17, UX-19.
- **Guard:** none yet.

## 17. Badges and counts

- **Used for:** a short status word or number next to a name. A badge is information: it never looks like a button.
- **Looks:** a small flat label with no hover, set next to a name.
- **Source:** `src/ui/badge`
- **Rules:** UX-8, UX-26, UX-17.
- **Guard:** none yet.

## 18. Messages and banner

- **Used for:** the four tones (Done, Note, Needs you, Problem); a button's one-line result; and the one app-wide banner slot.
- **Looks:** a box with a bar down its left side, an icon and a word for the tone, then one line of text.
- **Source:** `src/ui/message`
- **Rules:** UX-26, UX-27, UX-14, UX-17.
- **Guard:** none yet.

## 19. Empty, failed and error states

- **Used for:** a place with nothing to show, something that failed, or content that could not load. It says what, why and what next.
- **Looks:** a centred block with a short title, one line of why and one button for what next.
- **Source:** `src/ui/state`
- **Rules:** UX-6, UX-28, UX-3.
- **Guard:** none yet.

## 20. Selection bar

- **Used for:** acting on the items the user selected. It shows the count of what is selected and visible.
- **Looks:** a bar that appears when something is selected, with the count and the actions.
- **Source:** `src/ui/selection-bar`
- **Rules:** UX-7, UX-12, UX-13, UX-38.
- **Guard:** none yet.

## 21. Search bar and find layout

- **Used for:** the search or filter bar, and the layout of a page that finds things: the bar, then the chips or toolbar rows, then the content, always in that order at the same distances. The bar has an icon, the field, and one small x inside the field that empties it and keeps focus.
- **Looks:** a field with a search icon on the left and a small x inside on the right, then the chips, then the content.
- **Source:** `src/ui/search-bar`
- **Rules:** UX-31, UX-7, UX-16, UX-17.
- **Guard:** none yet.

## 22. Check box row

- **Used for:** one check box beside its label, with the explanation on its own line below. A choice that waits for Save uses it. A row tick and a filter chip use the same part with a hidden or styled label. It has a partial state (announced as mixed), an invalid state and a disabled state.
- **Looks:** a square box beside its label, with a quiet explanation on the line below.
- **Source:** `src/ui/check-row`
- **Rules:** UX-22, UX-16, UX-17.
- **Guard:** none yet.

## 23. Slider

- **Used for:** choosing one value on a line by dragging or pressing. It has a visible name, a track and a handle, and the current value in words given by the caller. Arrow keys step by one, Page Up and Page Down by a tenth, Home and End go to the ends. On a phone the value sits above the track so a thumb never covers it.
- **Looks:** a labelled track with a round handle and the value in words.
- **Source:** `src/ui/slider`
- **Rules:** UX-40, UX-16, UX-17.
- **Guard:** none yet.

## 24. Time axis list

- **Used for:** things that happen over time, read as one axis. It has a range bar (the chosen range, Clear, zoom out and zoom in), a chart of the range with one bar per period, and the rows under a period header with its count. The range bar and the period header dock under the top bar while the rows scroll. An empty period says so and offers to widen the range. An error keeps the rows already drawn.
- **Looks:** a range bar on top, a bar chart under it, then rows grouped under period headers that show a count.
- **Source:** `src/ui/time-axis`
- **Rules:** UX-33, UX-6, UX-16, UX-18.
- **Guard:** none yet.

## 25. Page jump map

- **Used for:** jumping to any page of a long paged thing by seeing all of them. It is a grid of page tiles in reading order, each a small picture with its number. The current page is ringed and says "Now". A tile jumps there and closes the map. A page that cannot be drawn keeps its number and a quiet "No picture". It opens from one button as a sheet. On a phone there are four tiles across.
- **Looks:** a grid of small page pictures, each with its number. The current one has a ring and the word Now.
- **Source:** `src/ui/page-map`
- **Rules:** UX-32, UX-16, UX-17.
- **Guard:** none yet.

## 26. Live log

- **Used for:** a program's lines as they are written. It has a title, a Show choice (everything, warnings and errors, errors only), Follow new lines, a Full window button that grows the card over the page (Esc and "Back to normal size" shut it), and one quiet note on what is kept and that secrets are taken out. Each line has a time, the level written out, and the message. Lines come from one helper, so a job writes one started line, a progress line at most once a minute, and one finished line. Its extension, the log viewer, is the log of one job as step folds. Each fold holds its lines. A search over every step can mark matches or show only matching lines, with the count in words. The failed or running step is open first, and its first error line is in view. A line number is a link. Long lines wrap, or scroll when wrapping is off. A line is a text node, never markup (UX-78). A line is also marked by kind for a screen reader. A running step follows its newest line until the reader scrolls up, and then offers a way back to it.
- **Looks:** a card with a title, a row of controls, and lines that each show a time, a level word and a message, in a monospace face.
- **Source:** `src/ui/live-log`
- **Rules:** UX-16, UX-17, UX-35, UX-78, UX-79.
- **Guard:** none yet.

## 27. Activity strip

- **Used for:** the one place that says what runs now. Closed, it is one line: the label, one running mark, the lead job's name, its bar, the count and time left, "+K more", and a button "Show all N jobs". Open, the lead shows in full and the others are aligned rows. One job shows no button. The choice is remembered per person, and a missing store never breaks it. A new or failed job opens it once. The lead is the job that ends last.
- **Looks:** a one-line strip with a running mark, the lead job's name and bar, and a button to open the rest. Open, it shows aligned rows.
- **Source:** `src/ui/activity-strip`
- **Rules:** UX-34, UX-19, UX-29, UX-17.
- **Guard:** none yet.

## 28. Dates, times and numbers

- **Used for:** the one formatter for every date, time, number, size, percent and time left. No screen builds its own string. The formats are in content.md.
- **Looks:** no look of its own. It gives every screen the same text for a date, a size and a count.
- **Source:** `src/lib/format`
- **Rules:** UX-18.
- **Guard:** none yet.

## 29. Table export

- **Used for:** the Export button of a table. It writes every row in the order shown, neutralises text that looks like a formula, and names the file for what it holds, then the date and time. A page that offers it does not name the file format in its lead.
- **Looks:** one quiet button at the end of a table's toolbar.
- **Source:** `src/ui/table-export`
- **Rules:** UX-39, UX-25, UX-18.
- **Guard:** none yet.

## 30. Picture card, grid and rail

- **Used for:** a thing that is a picture (a cover, a portrait, a photo) shown as a tile with its title and one quiet line. The whole tile is one link. A small badge may sit on the corner and a bar may show progress. Tiles sit in a grid that fills whole rows, or in one horizontal rail. A tile lifts a little on hover and focus, and never over the next tile. Placeholders keep the final size, so nothing moves while loading. Items that are not pictures are rows, not tiles.
- **Looks:** a picture tile with its title and one quiet line below. Tiles sit in an even grid or one sideways rail.
- **Source:** `src/ui/picture-card`
- **Rules:** UX-10, UX-11, UX-8, UX-16, UX-36.
- **Guard:** none yet.

## 31. Chart with a text alternative

- **Used for:** numbers over time or in shares, drawn as inline SVG to scale, labelled, in token colours. Each chart has a text or table alternative. A chart shows the top N and then "See all N". Key numbers are lettered figures, never tiles.
- **Looks:** a drawn chart with labelled axes and token colours, and a table or text under it. Key numbers are large lettered figures.
- **Source:** `src/ui/chart`
- **Rules:** UX-41, UX-17, UX-18, UX-11.
- **Guard:** none yet.

## 32. Shared component rules

- **Used for:** the rules every component above follows. A component that breaks one is extended, never copied (UX-2).
- **Looks:** no look of its own. It sets how the parts above treat each other.
- **Source:** `src/ui`
- **Rules:** UX-1, UX-2, UX-8, UX-13, UX-37.
- **Guard:** none yet.

| Component | Rule |
|---|---|
| Primary button | One per region. It is named by what it does. |
| Secondary button | Grouped in one actions row next to the primary. In a card, one per line at the card width. |
| Danger button | Always followed by the in-page question card (UX-9), never a browser box. |
| Link | Used for navigation, and inside running text. An action is never a plain link. |
| Metadata line | Quiet text with a middle dot between facts. Equal years collapse ("2015", not "2015-2015"). |
| Status text | Plain text, emphasis by weight. A warning is a quiet line with its action. |
| Tag | A small flat label with no hover and no focus. It never looks like a button. |
| Section | A heading with a hairline. No heavy boxes round ordinary content. |
| Panel | Only for a self-contained unit that needs framing. It is the one shared card. |
| Progress | A thin bar plus text ("page 12 of 24"), not a boxed chip. |
| Bulk action | Names its scope in the label ("Move all 12 files"), then a preview, then a question, then Undo. |

## 33. Other shared parts

- **Used for:** smaller parts that every screen shares. Reuse them, extend them, never copy them. The icon set: one set, and an icon beside a tone always has a word too (UX-26). The help line: one quiet line under a control, in a sentence that ends in a full stop. The compact row: one layout for an item and a group of items, with a 44 px tick target, a title on one line, one quiet second line, and at the end a size or a chevron that opens the group in place. The facts list: name and value pairs with a thin line between rows, each name above its value in a narrow card. The data hooks: the one way a screen loads and pages a list, so loading, empty and failed states are the same everywhere. Emoji are never functional icons: an icon that does a job is from the icon set. An emoji may mark a celebration.
- **Looks:** small shared parts: an icon, a quiet help line, a compact row and a facts list.
- **Source:** `src/ui`
- **Rules:** UX-2, UX-6, UX-8, UX-16, UX-17.
- **Guard:** none yet.

## 34. Change review

- **Used for:** reviewing a list of proposed changes before they are applied, such as the Review step of a wizard (component 4). A summary bar shows the counts. Each count filters the list when pressed. Change chips show the kinds of change, each with its count. A changed part is marked by more than colour: a word, an icon or a line style (UX-26). A conflict is never ticked by default, and a line says why it is a conflict. One sticky action at the bottom applies the ticked changes and shows their count.
- **Looks:** a bar of counts across the top, a row of chips under it, then the rows with a tick, a name and a mark for the kind of change. A bar fixed to the bottom holds the one action.
- **Source:** `src/ui/change-review`
- **Rules:** UX-4, UX-7, UX-12, UX-26, UX-17, UX-16.
- **Guard:** none yet.

## 35. Update window

- **Used for:** the whole update of a desktop app, in one window. Steps: Review, Downloading, Waiting for work to finish, Installing, Restarting, Done. It shows progress and Cancel where the updater supports it. The result is on Done ("Now running 1.2.3"). On Windows it is a native window; on macOS and Linux it is the app's own web window. An update nobody asked for ends with one desktop toast with the product icon that opens Done.
- **Looks:** the product band at the top with the product icon, the step line, one detail line, a progress bar and a button row at the right. It grows with its content; it has no scrollbar.
- **Source:** `components/windows-installer/update-window.ps1`
- **Rules:** UX-30, UX-63, UX-64, UX-65, UX-16, UX-17.
- **Guard:** the `-LayoutCheck` switch of the script, run at 100%, 150% and 200% text scale.

## 36. Installer artwork

- **Used for:** the banner and side picture of a Windows MSI installer that keeps the stock WixUI dialogs. A build script draws both from the tokens. A second product passes its own token variant.
- **Looks:** a surface-coloured banner with a primary band at its left edge, and a side picture with a primary panel. No other colour appears.
- **Source:** `components/windows-installer/make-installer-art.ts`, `components/windows-installer/installer-art.wxs`
- **Rules:** UX-55, UX-62.
- **Guard:** none yet.

## 37. Page sections

- **Used for:** the top level of every page. It stacks the page's sections with one gap, the section token `--ds-space-6`. A page never sets its own gap.
- **Looks:** a column of sections. Each section is marked `data-ds-section`.
- **Source:** `src/ui/layout` (`PageSections`, `Section`; the template is `parts/react-typescript/layout.tsx`)
- **Rules:** UX-66, UX-2, UX-16.
- **Guard:** `guards/design-guards/layout-roles.mjs` and `guards/design-guards/rendered-layout.mjs`.

## 38. Card grid

- **Used for:** cards side by side. It wraps from one column on a phone to as many as fit.
- **Looks:** equal columns with the card gap `--ds-space-5`.
- **Source:** `src/ui/layout` (`CardGrid`)
- **Rules:** UX-66, UX-16.
- **Guard:** `guards/design-guards/layout-roles.mjs`.

## 39. Form stack

- **Used for:** a form: labels, fields and hints, one under another.
- **Looks:** a column with the form gap `--ds-space-4`.
- **Source:** `src/ui/layout` (`FormStack`)
- **Rules:** UX-66, UX-16, UX-56.
- **Guard:** `guards/design-guards/layout-roles.mjs`.

## 40. Lifecycle parts

- **Used for:** install, update and remove, in the product's own web console and on a phone: `UpdateBanner` (ready, running, done, failed), `UpdatesCard` (policy, time window, channel, wait for running work, last check, admin lock), `UpdateHistory` (audit events), `RemoteUpdate` (phone, 360 to 393 px), `RemoveDialog` (Remove disabled until Keep my data or Delete my data too is chosen) and `FleetRows` (Up to date, Waiting, Needs you). Words come from the lifecycle words table.
- **Looks:** cards on the shared part class `ds-part`. Tokens only. Every state is a word, never colour alone.
- **Source:** `parts/react-typescript/` (copy to `src/ui/lifecycle`)
- **Rules:** UX-67, UX-4, UX-26, UX-16.
- **Guard:** `guards/lifecycle/parts-tokens.mjs` (LC-23) and `guards/lifecycle/states-render.mjs` (LC-24).

## 41. Question window and tray menu

- **Used for:** the native side of the lifecycle. One question window shows update progress and the remove question. The tray menu only notifies.
- **Looks:** the window is sized from its content and the text scale, never a fixed size. The tray shows one notice per event per 24 hours. A notification carries a title, a short body and one click target (a page URL of the local app or the web app), and no buttons. The page it opens holds the actions.
- **Source:** `parts/rust/question_window.rs`, `parts/rust/tray_menu.rs`
- **Rules:** UX-68, UX-69, UX-63, UX-64, UX-65.
- **Guard:** `guards/lifecycle/tray-modal.mjs` (LC-22, LC-30, LC-34) and `guards/lifecycle/states-render.mjs` (LC-30).

## 42. Text size choice

- **Used for:** the one control for the size of text. Seven steps: 70, 80, 90, 100, 110, 120 and 130 percent. It is a radio group with a roving tab stop: arrow keys move and choose, and Tab enters and leaves the group once. A sample line under the row takes the chosen size at once.
- **Looks:** seven equal buttons in one row, each label drawn at the size it stands for, so the row reads as a ramp. 100 percent is the middle one. The chosen button is filled and marked as checked, not by colour alone. On a phone the row wraps 3, 1, 3.
- **Source:** `src/ui/text-size`
- **Rules:** UX-70, UX-16, UX-17, UX-22.
- **Guard:** none yet.

## 43. Trend bars

- **Used for:** a small trend of one number in a row of a list. It always draws 32 bars of one fixed height, whatever the range. A bar's height follows its value between the lowest and the highest. A flat series draws mid-height bars. The tone (Done or Needs you) and the change are also said in words in the row (UX-73).
- **Looks:** a row of thin bars with a small gap, filling the width of the row. The tone colour is a token colour, never the only sign.
- **Source:** `src/ui/trend-bars`
- **Rules:** UX-73, UX-26, UX-17, UX-41.
- **Guard:** none yet.

## 44. Range control

- **Used for:** the one time range of an area that shows numbers over time. Every chart and table of the area reads this one range (UX-72). It is a segmented choice (component 12) without an All choice, with a quiet help line.
- **Looks:** the segmented choice with the chosen range marked by weight, an underline and the pressed state. The help line wraps under it on a narrow screen.
- **Source:** `src/ui/range-control`
- **Rules:** UX-72, UX-17, UX-16, UX-13.
- **Guard:** none yet.

## 45. Bulk confirmation

- **Used for:** asking before a removal of many items, in the page, and then showing the removal as it runs (UX-75). It names the count and a preview of what goes, asks once, shows progress while it works, and ends with what really happened and an Undo where one exists. It is not for one item: that is the question card (component 9).
- **Looks:** a card in the Needs you tone with the preview in columns (component 47) and a progress bar (component 16). The one primary is the danger button and says the count ("Remove 22 items").
- **Source:** `src/ui/bulk-confirm`
- **Rules:** UX-75, UX-4, UX-7, UX-9, UX-13, UX-29.
- **Guard:** none yet.

## 46. Problem row and Manual fix fold

- **Used for:** one problem and its fix. A problem row shows a status word and a title, one line of detail, what the app will do, and the button that does it. Under it, a fold named "I'll do it myself" holds the steps to do it by hand: a choice of operating system that starts on the user's own system, the numbered steps, and a line to copy. The fold is closed when the app can fix the problem, and open first when it cannot (UX-76). Passing checks fold under one line, "{n} checks pass". A plain fact is not a problem row: use the fact grid (component 8).
- **Looks:** rows with a thin divider. The buttons sit at the end of the row and wrap under the text on a narrow screen. The fold uses the shared details look. The system choice is the segmented choice (component 12).
- **Source:** `src/ui/problem-row`
- **Rules:** UX-76, UX-6, UX-26, UX-4, UX-17.
- **Guard:** none yet.

## 47. Pane columns

- **Used for:** two or three panes side by side that each hold their own list. The columns stack when they would be too narrow. Each pane keeps its own height and sits at the top, so a short pane never grows to match a long one (UX-77). Equal cards of one kind use the card grid (component 8).
- **Looks:** two or three columns aligned at the top. A pane never makes its column wider than its share, and its body does not scroll sideways.
- **Source:** `src/ui/pane-columns`
- **Rules:** UX-77, UX-10, UX-15, UX-16, UX-49.
- **Guard:** none yet.

## 48. Step list

- **Used for:** the steps of a job as a list of glyphs with times. Passed steps fold into one line. The running or failed step is open with its last lines. The next three steps show and the rest are counted. A job that passed folds whole under "All n steps passed". A step with a full log uses the log viewer (component 26).
- **Looks:** one row per step with a glyph, a name and a time. Each state has its own glyph and word, so colour is not the only sign (UX-79).
- **Source:** `src/ui/step-list`
- **Rules:** UX-79, UX-26, UX-17, UX-19.
- **Guard:** none yet.

## 49. Markdown lite

- **Used for:** a short text a program wrote, drawn safely: lines that start with "### " are headings, lines that start with "- " are list items and other lines are plain text. Nothing else is read: no links, images, bold or HTML. It is rendered as text nodes only, so the text can never add a tag (UX-78).
- **Looks:** the shared text look. A list is indented by one large step.
- **Source:** `src/ui/markdown-lite`
- **Rules:** UX-78, UX-17.
- **Guard:** none yet.

## 50. Status row, progress list and code diff

- **Used for:** small parts for a setup list. The status row is one line: a status word, a bold title, a detail and actions at the end. The progress list shows steps as done, now and next, in order (a list of a running wizard is component 4; a bar is component 16; a list of changes to review is component 34). The code diff shows one changed line, before and after.
- **Looks:** the shared row look. In the diff the removed line has a "-" mark and the added line a "+" mark, with the words "removed" and "added" for a screen reader. Tones come with words (UX-79).
- **Source:** `src/ui/status-row`
- **Rules:** UX-79, UX-26, UX-17, UX-16.
- **Guard:** none yet.

## 51. Meter and meter row

- **Used for:** a meter shows one measured value against its limit, as a filled bar with the value in words ("Memory 6.2 of 16 GB"). A meter row puts up to three meters of one thing side by side. A meter for a plain count turns the level colours off. The level is also said in words (UX-80). A wait that runs is a progress bar (component 16), not a meter.
- **Looks:** a thin filled bar with its name and value above it. Level colours are tokens and come with a word. In a row the meters share one width and one height.
- **Source:** `src/ui/meter`
- **Rules:** UX-80, UX-17, UX-26, UX-16.
- **Guard:** none yet.

## How to add a component

- Give it the next number.
- Write the five lines: Used for, Looks, Source, Rules, Guard.
- Looks says in words what it looks like. It holds no values: a token name or a size belongs in tokens.md.
- Cite the UX rules it follows by ID.
- Add a `CHANGES.md` entry.
