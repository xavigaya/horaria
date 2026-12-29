# Horaria manual

[Català](MANUAL.md) · [Castellano](MANUAL.es.md) · English · [Français](MANUAL.fr.md)

Horaria creates a school's timetables: you say who teaches what, and the program places the classes so that no teacher, group or room is in two places at once. It runs on your computer and the data never leaves it.

To install it, see the [installation guide](../installadors/GUIA.en.md). The screenshots in this manual show an invented school.

Horaria was made for secondary schools in Catalonia. “ESO” and “Batxillerat” are compulsory and upper secondary education, “CF” are vocational training courses, and iEduca is the management software many of these schools use.

## Contents

1. [Before you start](#1-before-you-start)
2. [School and year](#2-school-and-year)
3. [Step 1: Data](#3-step-1-data)
4. [Step 2: Workload](#4-step-2-workload)
5. [Step 3: Preferences](#5-step-3-preferences)
6. [Step 4: Generate](#6-step-4-generate)
7. [Step 5: Adjust](#7-step-5-adjust)
8. [Step 6: Export to iEduca](#8-step-6-export-to-ieduca)
9. [Downloading and printing](#9-downloading-and-printing)
10. [Importing Excel files](#10-importing-excel-files)
11. [Backups](#11-backups)
12. [Log](#12-log)
13. [Problems and solutions](#13-problems-and-solutions)
14. [Glossary](#14-glossary)
15. [Privacy and licence](#15-privacy-and-licence)

---

## 1. Before you start

### The six steps

The steps are on the left, in order. This is the usual path:

1. **Data:** teachers, groups, subjects and rooms.
2. **Workload:** which subjects each group has, with whom and for how many hours.
3. **Preferences:** the hours each teacher would like to have free. Optional.
4. **Generate:** the program makes the timetable.
5. **Adjust:** you make changes by hand.
6. **Export:** you get the file for iEduca.

You can go back whenever you like. If you change data after generating, the program warns you that the timetable no longer matches it.

### The buttons

Many buttons only have an icon. **Hover over them** to see what they do. The ones you will see most:

| Icon | What it does |
|---|---|
| Sheet with a down arrow | Downloads the Excel file (the small blue one next to the text downloads the template) |
| **+** | Adds |
| Sheet with an up arrow, in dark blue | Imports a file |
| Pencil | Edits the row |
| Bin | Deletes the row (it asks you to confirm first) |
| Floppy disk | Saves |

There are four more at the bottom left: **Download everything (Excel)**, **Backups**, **Log** and **Close Horaria**.

### The line at the very bottom

It shows the program version, the licence, the timetable engine (with a link to its website) and links to this manual and the source code (the links need an internet connection). Click **Horaria** and the version number to see more details and copy the version, which is useful when reporting a bug.

![Window with the program details](img/en/15-quant-a.png)

### New version notice

*From version 0.13.*

In this same window you can tick **Tell me when there is a new version**. Once a day, the program checks on GitHub which is the latest. It sends no data. If there is a new one, a link to download it appears at the very bottom: it never installs itself.

If you do not tick it, the program never connects to the internet.

On the right you may see a reminder to save a [copy outside this computer](#11-backups).

### Blocks

A **block** is a department (for example, Computing) or a set of courses that share timetables and teachers (for example, ESO and Batxillerat).

- **Groups** and **subjects** belong to one block.
- **Teachers**, **rooms**, **time slots** and **meetings** are shared by all blocks.

Choose the block at the top right. Blocks can be generated separately or all at once.

### Saving and closing

In pop-up windows, changes are saved with the floppy disk button. Checkboxes and menus placed directly on the screen, such as the rules, are saved automatically. There is no general save button.

To close the program, use **Close Horaria**. If you only close the browser tab, it keeps running.

---

## 2. School and year

![Start screen, with the list of timetables, the import option and the form for a new timetable](img/en/01-institut-i-curs.png)

This is the first screen. Each school and year is a separate timetable. To come back to it, click the box at the top left, **Change school or year**.

### Choosing the language

At the top right: Catalan, Spanish, English or French. It changes the screens, the messages and the Excel files. What the school writes (names of groups, subjects…) is not translated.

### Creating a new timetable

Under **New timetable**, type the school and the year (like this: 2027-2028) and choose what it is **based on**:

| Based on | What happens |
|---|---|
| **From scratch** | It starts empty, with no blocks |
| **A copy of…** | Copies a timetable you already have. You choose **the data and the teaching workload** or **only the data** |
| **A file downloaded from Horaria** | Brings in the data from a “Download everything” `.xlsx` or from a `.db` |

The original is never modified, and the new timetable starts with no classes placed.

> **Tip:** for a new school year, make a copy of the previous one and change only what you need.

### Importing an existing timetable

**Import an existing timetable** brings in a whole timetable from another computer:

- with a **.db** file, including the generated timetable and the adjustments;
- with the “Download everything” **Excel** file, everything except the generated timetable.

If you already have a timetable for the same school and year, the program asks you for another name.

---

## 3. Step 1: Data

![Data screen, with the list of teachers](img/en/02-dades.png)

### First, the blocks

A timetable made from scratch has no blocks. Create the first one with **New block**, at the top right.

**The name matters:** if it contains “ESO” or “Batxillerat”, the block starts with the usual values for those courses; otherwise, with those for vocational training.

| Starting value | ESO and Batxillerat | Vocational training |
|---|---|---|
| Groups' shift | Morning | All day |
| Consecutive hours of a subject | 1 | 2 |
| Teachers on cover duty each hour | 4 | 2 |
| Groups start every day in the first hour | Yes | No |
| A long session may span the break | No | Yes |
| One-term subjects | Yes | No |

Except for one-term subjects, all of this can be changed later. A block can only be deleted if it has no groups or subjects.

### The four lists

| List | Columns | Notes |
|---|---|---|
| **Teachers** | Code, Name, Department | The department is needed for department meetings. Do not enter ID card numbers |
| **Groups** | Code, Name | Those of the chosen block |
| **Subjects** | Code, Name, Department, Hours per day | “Hours per day” says how many are taught in a row: 1, 2 or 3 |
| **Rooms** | Code, Name | Include the gym, workshops and laboratories |

The **code** identifies each item and cannot be repeated. Upper and lower case do not count: `P1` and `p1` are the same code. If you need to export to iEduca, use the same codes as there.

When you delete a subject, a teacher or a block, its constraints are deleted too (hours that are not allowed, meetings attended, rules of the block). If you use the code again later, it starts afresh.

Each list can be filled in with **+** or by importing a file (see [Importing Excel files](#10-importing-excel-files)).

### Searching, sorting and filtering

- **Search…** looks through the whole list.
- Clicking a **column title** sorts by it. The second click reverses the order and the third removes it.
- Below each title is the **filter** for that column.

This also works in “Workload”, “Preferences” and “Log”.

---

## 4. Step 2: Workload

It has five tabs. Start by checking the **Time slots**, and then fill in the **Assignments**.

### Time slots

These are the hours of the day, Monday to Friday, the same for all blocks. Each one has a number, a start, an end and a type: **Class** or **Break**. The number must be the same as in iEduca.

The program comes with a starting set: check that they match your school's.

When you delete a time slot, the program tells you what uses it (classes, preferences, meetings…). Those things no longer count, but they are not deleted: they come back if you create another time slot with the same number.

### Assignments

![Assignments tab](img/en/03-carrega.png)

Each row says which subject a group has, with whom and for how many hours a week.

![Window for editing an assignment](img/en/04-assignacio.png)

| Field | What to enter |
|---|---|
| **Group** and **Subject** | From the chosen block |
| **Teacher** | Can be left empty if not known yet |
| **Co-teachers** | Other teachers in the same class, separated by commas |
| **Weekly hours** | The total for the week |
| **Distribution** | How the hours are split: `2+1` is one two-hour session and one one-hour session. Empty: decided by the subject's “Hours per day” |
| **Same time** | A label for rows that must take place at the same time |
| **Term** | Only in ESO and Batxillerat, if the subject does not last all year |
| **Room** | Empty: the group's room |

#### Rows at the same time

This is for optional subjects or classes that must take place at the same moment. Put the **same label** (for example, `OPT1`) on all the rows that must coincide. They must have the same hours and the same distribution.

If these rows split a group, they do not use the group's room: choose one for each row.

#### One-term subjects

When subjects take turns during the year, give each row its term and the same “Same time” label. Example with the label `ROT`:

| Group | Subject | Term | Same time |
|---|---|---|---|
| 1A | Music | 1st | ROT |
| 1A | Art | 2nd | ROT |
| 1B | Art | 1st | ROT |
| 1B | Music | 2nd | ROT |

If a one-term subject has no label, the program warns you that the hour is free for the rest of the year.

### Roles

Form tutor, coordination, library, ICT support… They have no fixed time: the program puts them in free hours of the generated timetable. For each one, enter the teacher, the hours and how it counts:

| Counts as | What it means |
|---|---|
| **Teaching** | Taken from the 18 teaching hours |
| **On-site hours** | Part of the 6 hours to be spent at school |
| **Separate** | Not taken from anywhere, like management hours |

### Hours per group

![Hours per group tab, with a split group](img/en/05-hores-per-grup.png)

With the pencil you decide, for each group:

- the **shift**: morning, afternoon or all day;
- whether it **starts every day in the first hour**;
- **from what time and until what time** it has classes;
- the **planned weekly hours**, to check that everything adds up;
- the **group's room**, where classes take place unless another one is given;
- whether it is **split from** another group.

The **Status** column compares the assigned hours with the planned ones: “Matches”, “missing”, “too many” or “They don't fit”.

#### Split groups

If a group is part of another one, enter the whole group its students come from in **Split from**. That way they will never have classes at the same time. If its students come from two groups, enter both.

Groups split from the same group can have classes at the same time as each other.

### Hours per teacher

![Hours per teacher tab](img/en/06-hores-per-docent.png)

It adds up all the blocks. With the pencil you enter each teacher's planned teaching hours: 18 full time, 12 for two thirds, 9 for half time.

- **Status** compares classes and teaching roles with the planned hours.
- **On-site hours** says how many are taken up by meetings, cover duty and roles. The maximum is 6, or the proportional part for reduced hours.

---

## 5. Step 3: Preferences

These are the hours each teacher would like to have free. **The reasons are never recorded.** If you do not collect them, go straight to “Generate”.

### Collecting them with Excel

1. Click **Download the Excel file**. There is one row per teacher.
2. Fill it in. For each day, enter the start time of the classes to be kept free, separated by commas: `8:40, 9:35`.
3. Click **Import a file**. Empty rows change nothing.

### Entering them on screen

![Window with a teacher's preferences](img/en/07-desiderata.png)

With the pencil you can ask for:

- **specific hours**, up to a maximum per teacher set at the top of the screen (4 to start with);
- **a free day or half day**;
- **no first or last hour**, in the morning or in the afternoon.

### Mandatory or preferred

- If marked **Mandatory**, it is always met. If that is impossible, there is no timetable.
- Otherwise it is a **preference**: the program meets it as long as a timetable can still be found.

> **Tip:** mark only a few as mandatory. The more there are, the harder it is to find a timetable.

After generating, the **Met** column says what could not be met for each teacher: in red if it was mandatory, in orange if not.

---

## 6. Step 4: Generate

![Generate screen, with a group's timetable](img/en/08-genera.png)

### Check before generating

![Check before generating, open](img/en/14-comprovacio.png)

Click **Check before generating** to see, in a single list, what you may have missed in the chosen block: groups whose hours do not add up or with no assignments, classes without a teacher or a room, and teachers with more or fewer hours than planned. Click a title to go where it can be fixed.

You can generate anyway: it is only a warning.

### Generating

- **Generate the timetable** does the chosen block. It respects the hours teachers and rooms already have in other blocks.
- **Generate all blocks** works them out together. This is the best way to meet the rules.

**Groups with no free hours in between**, if ticked, avoids gaps in the students' timetables.

It can take a few minutes, especially with preferences. Generating again replaces the timetable; if you had adjusted it by hand, the program warns you first. A backup is always saved.

While it works, the screen says what it is doing and for how long. The red button, **Stop generating**, stops it and keeps the previous timetable.

During generation you can look at everything, but do not change the data: if you change something it depends on, the result is discarded and the previous timetable is kept. The same timetable cannot be generated twice at once either.

### Rules and cover duty

![Rules for teachers and cover duty](img/en/09-regles.png)

Click **Rules and cover duty** to open them.

| Rule | Applies to |
|---|---|
| Long sessions may span the break | The chosen block |
| Free hours between classes, maximum per week | All teachers |
| On a day with classes, at least 2 or 3 | All teachers |
| Teachers on cover duty each hour | The chosen block |
| Cover duties per teacher per week, maximum | All teachers |

**Cover duties** are shared out automatically once the classes are placed, among those who have classes that day. If some are missing, the program says in how many hours; see the **Cover duty** tab.

### Meetings

During a meeting, those attending have no classes or cover duty. There are two kinds:

- **Department meetings:** choose the day and time for each department.
- **Other** (staff meeting, management team…): with **Add a meeting** you choose the day, the time, how long it lasts and who attends.

### Subjects at certain hours

For each subject, untick the hours when it **cannot** be taught. Clicking an hour changes it for every day at once.

### Viewing the timetable

You can view it **by group**, **by teacher**, **by room**, or see the **cover duty**. The buttons on the right download or print what you see, or all the timetables at once.

### Comparing several proposals

*From version 0.13.*

![Three timetable proposals to choose from](img/en/18-propostes.png)

In **Proposals** you can choose how many timetables you want, up to five. When you generate, the program makes them one after another and the timetable you have **does not change**. Each one takes as long as a normal generation.

Then open **Timetable proposals** and compare them. The best value in each column is shown in green:

| Column | What it counts |
|---|---|
| Unmet preferences | Teachers' requests that could not be respected |
| Teachers' free hours between classes | Those of the whole week, adding up all teachers |
| Missing cover duties | Hours without enough teachers on cover duty |
| Other problems | Those that “Adjust” would show in red |

Click **Use this one** and look at it like any other timetable. You can switch to another as many times as you like, including the one you had before. If adjustments made by hand would be lost, it asks you first. If you change data involved in them, the proposals are no longer valid and must be generated again.

### Seeing what has changed

*From version 0.12.*

![Changes from the previous timetable](img/en/17-canvis.png)

After generating again, open **Changes from the previous timetable**. For each subject and group, it says which hours it has left and which it has now. You can search for a teacher or a group.

If you preferred the earlier one, click **Go back to the previous timetable**. The two timetables are swapped: if you change your mind, you can go back the same way. Only the timetable from before the last generation is kept; to go further back, use the [backups](#11-backups).

### If no timetable is found

The program explains why on the same screen, and all the details are kept in the [Log](#12-log): what was asked for, where it got stuck and what would happen if each rule were relaxed. See also [Problems and solutions](#13-problems-and-solutions).

---

## 7. Step 5: Adjust

![Adjust screen, with a class selected](img/en/10-retoca.png)

### Moving a class

1. Choose whether to view it **by group** or **by teacher**, and which one.
2. Click the class you want to move.
3. Click the hour where you want it.

When you select the class, each hour is coloured:

| Colour | What it means |
|---|---|
| **Green** | No problem |
| **Orange** | Possible, but it breaks something. The program says what and lets you decide |
| **Grey** | It cannot go there |

If the group already has a class at that time, the two **are swapped**. “Same time” rows and sessions longer than one hour move as a whole. To cancel, press **Esc**.

**Undo the last change** goes back.

### Pinning classes

*From version 0.12.*

![Adjust screen, with two pinned classes](img/en/16-fixades.png)

If you like a class where it is, pin it: it will not move when you generate again.

1. Click the class.
2. Click the pin button, **Pin the selected class**.

Pinned classes show a pin. The whole session is pinned, with everything at the “Same time”. To undo it, select the class and click the button again, or click **Unpin them all**.

- You can move a pinned class yourself, but it is not swapped when you move another one.
- If you change the teacher or the room in “Workload”, the hour is kept. If you remove the assignment, the program tells you it is no longer there.
- If a pinned class cannot be where it is (because of a meeting, for example), the program says so and generates nothing until you move or unpin it.

> **Tip:** the more classes you pin, the less room the program has to find a timetable.

### Moving roles

Role hours are moved in the same way, but only from the **by teacher** view. Cover duties are shown but cannot be moved: they are shared out again automatically.

### Pending problems

At the top is the list of everything the block's timetable does not meet, whether or not it comes from an adjustment. Click a problem to see it in the timetable: in **red**, what needs solving; in **orange**, preferences that are not mandatory and are not met. It disappears by itself when solved. The list can be downloaded as an Excel file, with a column that says whether it needs solving.

---

## 8. Step 6: Export to iEduca

![Export screen](img/en/11-exporta.png)

1. **Check the warnings**, in brown. They say, for example, if a block has no timetable yet or if a code is missing.
2. **Enter the iEduca codes** for hours without a group: cover duty, meetings and roles. If you leave one empty, those hours are not in the file.
3. If there are one-term subjects, enter the **term dates**.
4. Click the button at the top right, **Download for iEduca**.
5. Import the file into iEduca.

The codes of teachers, groups, subjects and rooms, and the time slot numbers, must be the same as in iEduca.

---

## 9. Downloading and printing

| What you want | Where it is |
|---|---|
| A list | **Download the Excel file**, in each list. Only the rows you see, in the same order |
| All the lists | **Download everything (Excel)**, at the bottom left |
| One timetable, or all of them | “Generate”, buttons on the right: Excel or print |
| A PDF | Click **Print** and choose “Save as PDF” in the print window |
| The pending problems | “Adjust”, **Pending problems** |
| The file for iEduca | “Export” |

“Download everything” also includes the preferences, rules, cover duty and meetings, and can be used to create another timetable.

---

## 10. Importing Excel files

### How to do it

1. **Download the template** with the small icon next to the list's text.
2. Fill it in. Row 2 is an example and is not imported. Each column has an explanation, and there is an instructions sheet.
3. Click **Import a file**.

You can also download the list, change it and import it again. A file made in one language can be imported even if you have chosen another.

`.xlsx` files and iEduca listings are accepted. If you have an old `.xls`, save it as `.xlsx` first.

### What happens to what was already there

| What you import | What it does |
|---|---|
| **Data** (teachers, groups…) | Adds what is new and updates what has the same code. It deletes nothing, and an empty field does not change what was there |
| **Assignments** | Replaces those of each group and subject pair in the file |
| **Roles** | Replaces the role if that teacher already had it |
| **Hours per group** | Changes only the columns and cells you fill in. To remove a split, write “None” |
| **Preferences** | Changes only those of teachers with some request in the file |

If there is an error in the assignments, roles, hours per group or preferences, **nothing is imported** and the program says which rows need correcting.

---

## 11. Backups

![Backups screen](img/en/12-copies.png)

The program makes them automatically when it opens and before importing, generating, changing, deleting or restoring. The last 30 automatic ones are kept, plus all those you make by hand.

- **Back up now:** before an important change.
- **Restore:** goes back to the data of that moment, including the iEduca codes and the term dates. Only the current school and year are kept. A backup of the current state is saved first.
- **Download the data:** gets the whole timetable in a `.db` file. The name includes the date and time; so does “Download everything (Excel)”.

If a backup is shown as **Damaged**, its file has been corrupted and cannot be restored. Use the one before or after it. The program does not delete it, and the other backups still work.

If the timetable itself is corrupted, it is shown as **Damaged** in “School and year”. Click **See the backups** and restore one.

> **Important:** the backups are on the same computer. In case it breaks down, use “Download the data” from time to time and keep the file somewhere else.

The program reminds you at the bottom right if you have never done it, or if it has been 14 days or more and you have changed something since. “Download everything (Excel)” counts too.

### Taking a timetable to another computer

1. On the original computer, click **Download the data**.
2. On the other one, on the “School and year” screen, click **Choose the file…** under “Import an existing timetable”.

They are not synchronised: if you work on two computers, be careful to know which version is the right one.

---

## 12. Log

![Log screen](img/en/13-registre.png)

It records changes, imports, generations, downloads and errors. Viewing screens is not logged. It can be filtered, sorted and downloaded.

It is especially useful to find out **why no timetable was found**: look for the “Generate the timetable” row with the result “Error”.

It is kept only on your computer, and it may contain teachers' codes and names: be careful if you send it to anyone.

---

## 13. Problems and solutions

### No timetable is found

Try these, in this order:

1. **Read the reason** shown on the screen.
2. In “Workload”, see if any group or teacher says **They don't fit** or **too many**.
3. Remove **mandatory** preferences, or leave them as preferred.
4. Raise the teachers' maximum of **free hours**, or remove the minimum of hours per day.
5. Untick **Groups with no free hours in between**.
6. In “Hours per group”, say that some group **can start later**.
7. Move classes from the fullest **rooms** to others.
8. Try **Generate all blocks**: a finished block may leave no space for the new one.

### “The room needs more hours than are available”

There are too many classes in the same room. Change the room of some of them in “Assignments”, or a group's shift.

### It says the data has changed

You have changed something after generating. The timetable is still shown, but it may no longer match. Generate it again when you finish making changes.

### Teachers on cover duty are missing

Raise the maximum of cover duties per teacher or ask for fewer each hour, in “Rules and cover duty”. Nobody whose on-site hours are already full is given more.

### A file is not imported

The message gives the row and the reason. The most common causes are a code that does not exist in “Data” or a column with a different name. Use the template.

### I deleted or changed something by mistake

Go to **Backups** and restore the one from before the change. In “Adjust” you can use **Undo the last change**.

### It says some codes differ only in upper and lower case

The timetable was made with an old version, which allowed codes such as `P1` and `p1`. The program never merges them on its own. If they are the same person, group, subject or room, move the classes to one of them and delete the other. Meanwhile, each class goes to the code written exactly the same way.

### It says a code does not exist but is still used somewhere

It comes from an old version or from a file changed outside the program. The warning in “Data” says where it is used. Fix it there. If you cannot find it on screen, create the code with the same name and delete it: that removes what was left.

### I can't find the open program

Open Horaria as usual: if it was already running, the tab appears again.

### The program says it can't find the FET engine

The installers include it. If you opened the program without installing it, you need the `fet` package.

If you find a bug, you can report it on the [GitHub issues](https://github.com/xavigaya/horaria/issues) page. It is public: **never post school data or people's names there**.

---

## 14. Glossary

| Word | What it means |
|---|---|
| **Assignment** | A subject taught by a teacher to a group, with its weekly hours |
| **Block** | Department or courses that share timetables and teachers |
| **Co-teaching** | Two or more teachers in the same class |
| **Cover duty** | An hour when a teacher is available to stand in for absent colleagues |
| **Distribution** | How a subject's hours are split over the week |
| **On-site hours** | Hours at school that are not classes: cover duty, meetings and some roles |
| **Preferences** | What a teacher asks for in their timetable |
| **Session** | A continuous class, of one hour or more |
| **Split group** | Group made up of some of another group's students |
| **Time slot** | Each hour of the day, for classes or for a break |
| **Workload** | All the assignments together |

---

## 15. Privacy and licence

The data is kept only on your computer:

- **Windows:** `%LOCALAPPDATA%\Horaria\dades`
- **Linux:** `~/.local/share/horaria`

Teachers' names are personal data. They also appear in the Excel files, the backups and the Log: handle those files with care.

© 2026 xavigaya, Claude and Codex.

Horaria is free software under the [AGPL licence, version 3](../LICENSE), the same as the [FET](https://www.lalescu.ro/liviu/fet/) engine, by Liviu Lalescu and Volker Dirr, which is what places the classes.
