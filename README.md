# Threads Auto-Post (Meta Threads API)

Write posts in `posts.csv`. GitHub Actions checks every 30 minutes and publishes any post whose time has come (Malaysia time). It costs nothing and your PC can stay off.

---

## Step 1: Create the Meta app (about 10 min)

1. Go to **developers.facebook.com → My Apps → Create App**.
2. Use case: choose **"Access the Threads API"**. You don't need to connect a business portfolio.
3. Open **Use cases → Threads API → Customize**:
   - **Permissions**: make sure `threads_basic` and `threads_content_publish` are added.
   - **Settings**: in **Redirect Callback URLs**, add `https://localhost/`.
     Also fill in the Uninstall and Delete callback URLs (`https://localhost/` works).
   - Copy your **Threads App ID** and **Threads App Secret** from that page. These are *not* the main Facebook App ID.
4. **App roles → Roles → Add People → Threads Tester** → enter the Threads username you want to post as.
5. On that Threads account: **Settings → Account → Website permissions → Invites** → **Accept**.

> The app can stay in **Development mode**. You only need App Review if *other people* will connect their accounts. Posting to your own or your client's tester account works without review.

## Step 2: Get your token (one time)

**Easiest:** Meta Developer → your app → Use cases → Threads API → Settings → **User Token Generator** → **Generate Access Token** next to your tester account. This gives you a 60-day token, so you can skip `get_token.py`. `THREADS_USER_ID` is optional; the script uses `me` by default.

**Alternative (script):**

```bash
pip install -r requirements.txt
export THREADS_APP_ID=xxxxxxxx
export THREADS_APP_SECRET=xxxxxxxx
python get_token.py
```
Open the link, click **Allow**, then paste the URL you land on (the `https://localhost/?code=...` page will fail to load, which is expected).
The script prints **THREADS_USER_ID** and **THREADS_ACCESS_TOKEN**.

Test it right away:
```bash
export THREADS_USER_ID=...
export THREADS_ACCESS_TOKEN=...
python threads_autopost.py --now "Test post dari API 🚀"
```

## Step 3: Put it on autopilot (GitHub Actions)

1. Create a **private** GitHub repo and upload all these files, including the `.github` folder.
2. **Repo → Settings → Secrets and variables → Actions → New repository secret**:
   - `THREADS_ACCESS_TOKEN`
   - `GH_PAT`: a fine-grained personal access token for this repo with **Secrets: Read and write** permission. The token-refresh job uses it to save the new token.
3. **Actions tab** → enable workflows → open **Threads auto-post** → **Run workflow** to test it.

The token lasts 60 days. `refresh-token.yml` renews it on the 1st and 15th of each month, so you never have to log in again (unless you change your password or remove the app).

## Daily use

Edit `posts.csv` (on GitHub or in Excel/Sheets, saved as CSV):

| scheduled_at | text | image_url | topic_tag | status | post_id |
|---|---|---|---|---|---|
| 2026-12-10 09:00 | Your post… | *(optional public image link)* | *(optional, one tag)* | *(leave blank)* | *(leave blank)* |

- Time is **Malaysia time**, in the format `YYYY-MM-DD HH:MM`.
- Max **500 characters** per post.
- `image_url` must be a public direct link to a .jpg or .png file. A Google Drive share link won't work; use a hosted URL such as your website, Cloudinary, or a GitHub raw link.
- The bot fills in `status` (`posted …` or `error: …`). To re-post a row, clear its status.
- Max 3 posts per run (`MAX_POSTS_PER_RUN`) so a backlog doesn't dump all at once.
- Preview without posting: `python threads_autopost.py --dry-run`

## Limits to know
- Threads allows about 250 API-published posts per 24 hours per profile.
- GitHub's scheduler can run 5–15 minutes late at busy times. Fine for social posting, not for to-the-second timing.

## Troubleshooting
| Error | Fix |
|---|---|
| `Invalid OAuth access token` | Token expired or was revoked. Run `get_token.py` again and update the secret. |
| `redirect_uri` mismatch | The URL in app settings must match `REDIRECT_URI` exactly, including the trailing `/`. |
| `Application does not have permission` | Add `threads_content_publish` in Use cases, then get a new token. |
| User not authorised | The Threads tester invite hasn't been accepted (Step 1.5). |
| Image error | The URL isn't publicly reachable or isn't a direct image file. |
