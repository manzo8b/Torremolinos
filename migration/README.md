# Legacy address compatibility

The regular production build runs first. This reviewed overlay checks that the new URLs respond successfully before replacing mapped HTML pages with canonical, meta-refresh and JavaScript redirects. These are not HTTP 301 responses. Assets and local-data app entry points are preserved. Browser data is not transferred automatically.

To restore the previous site, revert this migration commit and redeploy.
