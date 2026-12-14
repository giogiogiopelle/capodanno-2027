// Vercel Web Analytics initialization
// This file imports and initializes @vercel/analytics for the site
import { inject } from '@vercel/analytics';

// Inject the analytics script
// Mode 'auto' automatically detects development vs production
inject({
  mode: 'auto',
  debug: false
});
