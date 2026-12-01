# Advik Interior

**Transforming Spaces, Creating Dreams.**

A responsive website for Advik Interior, an interior and exterior design business. It's built with plain HTML, CSS and JavaScript, so there is no build step. An optional Python server adds saved enquiries and an admin panel, with no packages to install.

## Features

- Responsive layout for mobile and desktop
- Home, About, Services, Projects, Gallery and Contact sections
- Gallery filters for interior, exterior and commercial designs
- Free consultation form
- Call and WhatsApp buttons that stay on screen
- Password-protected admin panel (Python version only) to view, update and delete enquiries

## Services

| Service | Includes |
| --- | --- |
| Interior Design | Living room, bedroom, kitchen, bathroom |
| Exterior Design | House elevation, front design, bungalow, villa |
| False Ceiling | POP, gypsum, modern ceilings |
| Modular Kitchen | Kitchens, cabinets, storage |
| Furniture Work | Wardrobe, TV unit, bed, sofa |
| Commercial Interior | Office, showroom, restaurant, hotel |
| Renovation | Old house renovation, painting, flooring |
| 3D Design | 2D floor plan, 3D elevation, 3D interior visualization |

## Two ways to run it

| | Vercel (static) | Python server |
| --- | --- | --- |
| Website | Yes | Yes |
| Consultation form | Opens WhatsApp with the details filled in | Saves the enquiry, then offers WhatsApp |
| Admin panel | No | Yes, at `/admin` |

The Python version stores enquiries in a SQLite file. Vercel does not keep local files permanently, so only the static website is deployed there. To use the admin panel on Vercel, the app would need a hosted database.

## Run locally

You need Python 3.9 or newer.

```bash
git clone https://github.com/amit-sharma-ds/InteriorWeb.git
cd InteriorWeb
python app.py
```

On Windows, you can double-click `start.bat` instead. The first run asks you to choose an admin password.

- Website: http://127.0.0.1:8000
- Admin panel: http://127.0.0.1:8000/admin

To change the admin password:

```bash
python app.py --set-password
```

## Deploy on Vercel

1. In Vercel, choose **Add New > Project** and import this repository.
2. Keep the default settings. `vercel.json` sets `public` as the output folder.
3. Select **Deploy**.

Once the repository is connected, each push to `main` starts a new production deployment.

## Project structure

```text
public/
  index.html     Website
  photos/        Your own project photos
admin.html       Admin panel
app.py           Python server and enquiry API
start.bat        Starts the server on Windows
vercel.json      Vercel settings
```

## Add your own photos

1. Put JPG, PNG or WebP files in `public/photos/`. Use only letters, numbers, hyphens and underscores in file names.
2. In `public/index.html`, change the image `src`, for example to `photos/living-room.jpg`. Update its `alt` text and caption too.
3. When all the project photos are your own, remove the "coming soon" note in the Projects section.

## Privacy and security

- `.gitignore` excludes the `data/` folder, which holds customer enquiries and the admin password hash. Never commit it.
- Admin passwords are stored as salted PBKDF2 hashes, and repeated failed logins are temporarily blocked.
- If you host the Python version online, use HTTPS and permanent storage.

## Credits

Current photos are reference images from [Unsplash](https://unsplash.com), not completed Advik Interior projects. Fonts are Marcellus and Figtree from Google Fonts.
