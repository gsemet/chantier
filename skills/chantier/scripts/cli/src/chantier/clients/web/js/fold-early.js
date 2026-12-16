// Loaded before `main.js`, with a graph of two files: the sidebar takes its kept width before the
// first paint, so the page never shows it open and then collapsed.
import { applyFold } from './ui/sidebar-fold.js';

applyFold();
