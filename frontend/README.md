# Getting Started with Create React App

This project was bootstrapped with [Create React App](https://github.com/facebook/create-react-app).

## Available Scripts

In the project directory, you can run:

### `npm start`

Runs the app in the development mode.\
Open [http://localhost:3000](http://localhost:3000) to view it in your browser.

The page will reload when you make changes.\
You may also see any lint errors in the console.

### `npm test`

Launches the test runner in the interactive watch mode.\
See the section about [running tests](https://facebook.github.io/create-react-app/docs/running-tests) for more information.

### `npm run build`

Builds the app for production to the `build` folder.\
It correctly bundles React in production mode and optimizes the build for the best performance.

The build is minified and the filenames include the hashes.\
Your app is ready to be deployed!

See the section about [deployment](https://facebook.github.io/create-react-app/docs/deployment) for more information.

### `npm run eject`

**Note: this is a one-way operation. Once you `eject`, you can't go back!**

If you aren't satisfied with the build tool and configuration choices, you can `eject` at any time. This command will remove the single build dependency from your project.

Instead, it will copy all the configuration files and the transitive dependencies (webpack, Babel, ESLint, etc) right into your project so you have full control over them. All of the commands except `eject` will still work, but they will point to the copied scripts so you can tweak them. At this point you're on your own.

You don't have to ever use `eject`. The curated feature set is suitable for small and middle deployments, and you shouldn't feel obligated to use this feature. However we understand that this tool wouldn't be useful if you couldn't customize it when you are ready for it.

## Learn More

You can learn more in the [Create React App documentation](https://facebook.github.io/create-react-app/docs/getting-started).

To learn React, check out the [React documentation](https://reactjs.org/).

### Code Splitting

This section has moved here: [https://facebook.github.io/create-react-app/docs/code-splitting](https://facebook.github.io/create-react-app/docs/code-splitting)

### Analyzing the Bundle Size

This section has moved here: [https://facebook.github.io/create-react-app/docs/analyzing-the-bundle-size](https://facebook.github.io/create-react-app/docs/analyzing-the-bundle-size)

### Making a Progressive Web App

This section has moved here: [https://facebook.github.io/create-react-app/docs/making-a-progressive-web-app](https://facebook.github.io/create-react-app/docs/making-a-progressive-web-app)

### Advanced Configuration

This section has moved here: [https://facebook.github.io/create-react-app/docs/advanced-configuration](https://facebook.github.io/create-react-app/docs/advanced-configuration)

### Deployment

This section has moved here: [https://facebook.github.io/create-react-app/docs/deployment](https://facebook.github.io/create-react-app/docs/deployment)

### `npm run build` fails to minify

This section has moved here: [https://facebook.github.io/create-react-app/docs/troubleshooting#npm-run-build-fails-to-minify](https://facebook.github.io/create-react-app/docs/troubleshooting#npm-run-build-fails-to-minify)

## Floating Shopping Assistant Widget

- A persistent "Ask AI" button now floats at the bottom-right of the dashboard. Selecting it opens a glassmorphic chat surface backed by the isolated shopping assistant service.
- The widget surfaces Groq/SERP responses, top product picks, and curated deals without disturbing existing dashboard flows. If the backend is offline, it shows a graceful fallback message.
- Configure the destination backend URL via `frontend/.env`:

  ```env
  REACT_APP_CHATBOT_API_URL=http://localhost:9000
  ```

  When omitted, it defaults to `http://localhost:9000` (the local shopping_assistant backend). Provide your SERP/Groq/Stability keys there to enable live data.

Quick chips under the composer offer one-tap prompts (laptops under 50k, TWS comparisons, gift ideas) to demo the experience instantly.

## Product Search Alpha

An experimental tab "Product Search Alpha" has been added to the dashboard. It performs a direct Google Shopping lookup via a dedicated SerpAPI key, filters strictly for Indian e-commerce platforms (Amazon India, Flipkart, Myntra, Ajio, Reliance Digital, Croma, TataCliq, Nykaa, Meesho, JioMart, Snapdeal) and ranks results by review count (descending) then price (ascending). It reuses the existing offer card styles; no other existing search behavior was modified.

Backend endpoint: `GET /enhanced/product-search-alpha?q=QUERY&limit=12`

Returned JSON:

```json
{
  "query": "iphone",
  "results": [{ "title": "...", "price": 59999, "link": "...", "vendor": "Amazon" }],
  "total": 12,
  "took_ms": 245,
  "serp_used": true
}
```

Use this feature to quickly compare high-review products without invoking the broader multi-platform comparison logic.
