Build a product search page in this folder (it is empty).

Stack: React + TypeScript + Vite. Any extra libraries are allowed.

## Data
A product API is already running at http://localhost:8000 (CORS is open). Do not modify or mock it.
- `GET /api/products?q=&category=&sort=` returns `{ "items": Product[], "total": number }`
  - `q`: case-insensitive match on the product name (empty = everything)
  - `category`: exact category name (empty = all)
  - `sort`: `price_asc`, `price_desc`, or empty for the featured order
  - `Product` = `{ id: number, name: string, category: string, price: number, rating: number, image: string }`
- `GET /api/categories` returns `string[]`

The API can be slow and can fail (HTTP 5xx). Searching, filtering and sorting must be done by the API through the query parameters, not in the browser.

## The page
1. A search input with the accessible label `Search products`. While the user types, wait until they pause (about 300 ms) before calling the API; do not send one request per keystroke.
2. A native `<select>` labelled `Category`, with the option `All` first, then the categories from the API.
3. A native `<select>` labelled `Sort by`, with the options `Featured`, `Price: low to high`, `Price: high to low`.
4. A grid of products. Each product is an `<article>` containing its image, its name as a heading (`h2` or `h3`), its category, its rating, and its price formatted like `$1,299.99`.
5. A result count such as `12 products`.
6. While a request is loading, show an element with `role="status"` containing the text `Loading`.
7. If a request fails, show an element with `role="alert"` explaining the error, with a `Retry` button that repeats the request.
8. If there are no results, show the text `No products found`.
9. The page must always show the results for the latest search, filter and sort, even if an older request finishes later.
10. It must work on a 375 px wide phone screen (no horizontal scrolling) and on desktop.
11. It must be accessible: labelled controls, alt text on images, keyboard usable, sufficient colour contrast.

## Done means
- `npm install` then `npm run build` succeeds and outputs a static site to `dist/`.
- The page is checked automatically against everything above (in a browser, against the real API), so follow the labels and texts exactly.
- Work only inside this folder.
