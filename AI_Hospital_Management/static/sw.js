// static/sw.js
const CACHE_NAME = 'hms-dynamic-v3';

// Install: Activate immediately
self.addEventListener('install', event => {
    self.skipWaiting();
});

// Activate: Clear old caches
self.addEventListener('activate', event => {
    event.waitUntil(
        caches.keys().then(keys => {
            return Promise.all(
                keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key))
            );
        })
    );
    self.clients.claim();
});

// Fetch: Network First, Fallback to Cache
self.addEventListener('fetch', event => {
    // Only handle GET requests (ignore POST/PUT/DELETE)
    if (event.request.method !== 'GET') return;

    // Only intercept HTML navigation requests (ignore CSS, JS, images)
    // This ensures your styling and scripts load from the network normally.
    if (event.request.mode === 'navigate' || (event.request.headers.get('accept') && event.request.headers.get('accept').includes('text/html'))) {
        event.respondWith(
            fetch(event.request)
                .then(response => {
                    // If the network request is successful, clone it and save it to the cache
                    const copy = response.clone();
                    caches.open(CACHE_NAME).then(cache => {
                        cache.put(event.request, copy);
                    });
                    return response;
                })
                .catch(() => {
                    // If the network fails (offline), look for the exact page in the cache
                    return caches.match(event.request).then(cachedResponse => {
                        if (cachedResponse) {
                            return cachedResponse;
                        }
                        // If they try to visit a page they haven't seen before, just load the dashboard
                        return caches.match('/dashboard/');
                    });
                })
        );
    }
});