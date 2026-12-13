/* AeroCalculator, GPL-3.0-only. Batch Xplot11 driver, no display or event loop.
 * Fortran supplies screen-space coordinates. Geometry and numerical output
 * are written by the solvers themselves, independent of this driver. */
#include <stdlib.h>

static int width = 1000, height = 760;
void gwxopen_(int *w, int *h, int *depth) { *w=1600; *h=1200; *depth=24; }
void gwxrevflag_(int *rev) { *rev=0; }
void gwxresize_(int *w, int *h) {
    if (*w > 0) width=*w;
    if (*h > 0) height=*h;
}
void gwxwinopen_(int *x, int *y, int *w, int *h) { gwxresize_(w,h); }
void gwxstatus_(int *x, int *y, int *w, int *h) {
    *x=*y=0; *w=width; *h=height;
}
void gwxcolorname2rgb_(int *r, int *g, int *b, int *len, char *name, ...) {
    *r=*g=*b=0;
}
void gwxallocrgbcolor_(int *r, int *g, int *b, int *ic) { *ic=1; }
void gwxcurs_(int *x, int *y, int *key) { exit(64); }
void gwxcursc_(int *x, int *y, int *key) { exit(64); }
void gwxfreecolor_(int *n) {}
void gwxsetcolor_(int *n) {}
void gwxsetbgcolor_(int *n) {}
void gwxdash_(int *n) {}
void gwxpen_(int *n) {}
void gwxline_(int *a, int *b, int *c, int *d) {}
void gwxlinez_(int *x, int *y, int *n) {}
void gwxpoly_(int *x, int *y, int *n) {}
void gwxclear_(void) {}
void gwxclose_(void) {}
void gwxdisplaybuffer_(void) {}
void gwxdrawtobuffer_(void) {}
void gwxdrawtowindow_(void) {}
void gwxflush_(void) {}
