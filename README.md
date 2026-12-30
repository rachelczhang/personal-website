# rachel's website

Everything you edit is in the `content/` folder. The design lives in `theme/` and
the script that assembles the pages is `build.py`; you can leave both alone.

## 1. where each thing lives

| to change...                                   | edit...                                   |
|------------------------------------------------|-------------------------------------------|
| name, tagline, email, home-page buttons, menu  | `content/site.toml`                       |
| the intro blurb on the home page               | `content/home.md`                         |
| your photo                                     | save it as `content/images/profile.jpg`   |
| the cv page                                    | `content/cv.md`                           |
| publications (cv page and publications page)   | `content/publications.toml`               |
| what is on the misc page, and in what order    | `content/misc.md`                         |
| the videos in the music section                | `content/music.toml` (intro: `music.md`)  |
| the books in the reading section               | `content/reading.toml` (intro: `reading.md`) |
| the acknowledgments section                    | `content/acknowledgments.md`              |
| a downloadable CV                              | save it as `content/files/cv.pdf`         |

The misc page is assembled from other files: a line in `content/misc.md` that
says `{{include reading}}` is replaced by the text of `content/reading.md`.
Move those lines around to reorder the sections.

The `.md` files are plain text in Markdown:

    ## a heading
    A paragraph. *italics*, **bold**, [a link](https://example.com).

    - a list item
    - another

    ![description of an image](images/picture.jpg)

Images go in `content/images/`, other files (PDFs etc.) in `content/files/`.

On the cv page, ending a list item or a `###` heading with ` :: ` and a date puts
the date at the right edge of the line:

    ### University of Somewhere :: 2021 – 2024
    - Teaching Assistant, Physics 101 :: 2023

To add a new page, add its name to `pages` in `content/site.toml` and create
`content/<name>.md`. To remove a page, delete its name from that list.

## 2. see it on your own computer

One-time setup (needs Python 3.11 or newer):

    pip install -r requirements.txt

Then, from this folder:

    python build.py --serve

This opens the site at http://localhost:8000. Leave it running while you edit:
each time you save a file the site is rebuilt, and you refresh the browser to
see the change. Press ctrl+c to stop. The script also prints a list of
placeholders you have not filled in yet.

## 3. put it online (free, with GitHub Pages)

One-time setup:

1. On github.com, create a new **public** repository (for example `website`).
   Do not add a README, .gitignore or license to it.
2. In a terminal, from this folder:

       git init -b main
       git add .
       git commit -m "first version of my website"
       git remote add origin https://github.com/rachelczhang/personal-website.git
       git push -u origin main

3. On github.com, open the repository, then Settings -> Pages, and under
   "Build and deployment" set Source to **GitHub Actions**.
4. Open the Actions tab and wait for the "publish website" run to finish (about
   a minute). If it started before step 3 and failed, click "Re-run all jobs".
   The site is then live at `https://rachelczhang.github.io/personal-website/`.

From then on, updating the site is:

    git add .
    git commit -m "update"
    git push

GitHub rebuilds and republishes it by itself.

## 4. use your own domain (rachelczhang.com, registered at Squarespace)

1. In the repository on github.com: Settings -> Pages -> Custom domain. Type
   `rachelczhang.com` and save.
2. Log in to Squarespace -> Domains -> rachelczhang.com -> DNS -> DNS Settings.
   Delete any Squarespace default records for `@` and `www`, leave MX and TXT
   records alone, and add under Custom Records:

   | type  | host | data                  |
   |-------|------|-----------------------|
   | A     | @    | 185.199.108.153       |
   | A     | @    | 185.199.109.153       |
   | A     | @    | 185.199.110.153       |
   | A     | @    | 185.199.111.153       |
   | CNAME | www  | rachelczhang.github.io |

3. Wait. DNS changes can take up to a day, though it is usually much faster.
   When Settings -> Pages shows the domain as verified, tick **Enforce HTTPS**.

GitHub's own instructions, in case the screens change:
https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site

## good to know

- `lowercase = true` in `content/site.toml` shows the name, menu, headings and
  buttons in lowercase however you type them. Paragraph text is shown as typed.
- The email address is never written out whole in the pages. Visitors read
  "rcz20 at cam.ac.uk" and the button opens their mail app when clicked. This
  stops simple address harvesters, not determined ones.
- Colours are six variables at the top of `theme/style.css`.
- The `_site/` folder is the generated website. Never edit it by hand; it is
  recreated on every build.
