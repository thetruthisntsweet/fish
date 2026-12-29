# Numbers filled in from their files (LG19)

A number in the paper should come from the file it was saved in. Typed by hand it can be mistyped, and it stays as it was
when the file changes. `languages/lua/numbers.lua` is a small program that Pandoc runs while it turns a text into Word,
LaTeX or a web page. It looks up each number, and if one is missing it builds nothing.

## 1. How to use it

**In the text,** write a name in double braces: `The ban costs {{ban_e3}} a game.`

**In a list beside it,** say once where the number is and how to write it:

```
folder: ../../docs
ban_e3: misses.json | game=E and limit=3 and anyone=false | cost_banned.2 | fraction 100
```

That is the file, the row, the field (the second entry of `cost_banned`) and the way to write it. The file has 0.016667,
and the text gets 1/60. If the file is not a list of rows, leave the second part empty. If the rows are under a key, put it
after the file: `choice-gain.json rows`.

| Way to write it | Gives |
|---|---|
| `whole` | 730,264 |
| `2 decimals` | 0.18 |
| `1 percent` | 85.2% |
| `fraction 100` | 1/60: the one fraction with a bottom number up to 100 that the saved number can be |
| `text` | what the file has, as it is |

**Then build it** ([Pandoc](https://pandoc.org) 3.1 or later, `brew install pandoc`):

```bash
pandoc paper.md --lua-filter languages/lua/numbers.lua -M numbers=paper-numbers.txt -o paper.docx
```

[languages/lua](../languages/lua/README.md) has an example to build.

**What it says at the end:** names in the list that the text never uses, and every number that was typed by hand, with the
words round it. Many are right to type, such as a year. It is a list to look through and stops nothing.

## 2. Three things to know

- **In a Word draft, keep names out of formulas.** Word's formulas drop the braces before the program can see them, and then
  the name itself is printed. Everywhere else in Word it works, and in Markdown it works in formulas too.
- **In a draft written straight in LaTeX it does not work,** since double braces mean something else there.
- **Only what is saved can be filled in.** If the text needs "twice as many" or "the least of the twelve", the script that
  makes the results has to save that number too.

For a PDF by way of LaTeX, use `--pdf-engine=xelatex`: the minus sign is a real one, which the older engine does not know.

## 3. The trial

[miniature.md](miniature.md) has its numbers from four results files, typed by hand. `scripts/fill_numbers.py trial` writes
its tables of results and some of its sentences again with names, fills them in, and compares.

- **One number was wrong.** The first team's leakage in D with five asks was given as 0.19 bits. The file has 0.1847, which
  is 0.18. It had been so since the page was written on 25 December 2026, nothing else quoted it, and nothing was
  concluded from it. It is put right.
- **The other 156 were right:** 144 in the tables and 12 in the sentences.
- **Nine could not be filled in,** since no file has them as numbers. Six are costs worked out from two saved values, and
  three are the least and the most of many games. They were checked by hand and are right.

## 4. Mistakes planted in a copy

`scripts/fill_numbers.py plants` puts one thing wrong at a time in the example. All were noticed:

| Mistake | What happens |
|---|---|
| a results file missing, or cut short | it stops |
| a field renamed in the file | it stops |
| a name that is not in the list, or has a wrong mark in it | it stops |
| a line that fits two rows, or none | it stops |
| more decimals than the file has | it stops |
| a fraction the file has too few digits to tell | it stops |
| a whole number asked for where there is none | it stops |
| a name in the list that the text never uses | it says so |
| a number typed over a name | it says so |
| a number changed in the results file | the text follows it |

## 5. What it cannot tell

Whether the file is right, and whether the sentence round the number is.
