// Tokens taken from optifindlabs.com (CSS custom properties on :root).
import {loadFont as loadInter} from '@remotion/google-fonts/Inter';
import {loadFont as loadInterTight} from '@remotion/google-fonts/InterTight';
import {loadFont as loadMono} from '@remotion/google-fonts/JetBrainsMono';

const subsets: ('latin' | 'latin-ext')[] = ['latin', 'latin-ext'];
export const DISPLAY = loadInterTight('normal', {weights: ['600', '700', '800'], subsets}).fontFamily;
export const BODY = loadInter('normal', {weights: ['400', '500', '600'], subsets}).fontFamily;
export const MONO = loadMono('normal', {weights: ['400', '500'], subsets}).fontFamily;

export const C = {
  bg: '#0e1a2e', // --navy-deep
  navy: '#14233c',
  navyLine: '#2c4061',
  white: '#ffffff',
  muted: '#b4bfcc', // --on-navy-muted
  slate: '#5a6676',
  green: '#3dd6a3', // --green-bright
  greenMid: '#1d9e75', // --green
  worse: '#e5735f',
};
