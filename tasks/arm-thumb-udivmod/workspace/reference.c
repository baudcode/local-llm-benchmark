unsigned long long udivmod_ref(unsigned n, unsigned d)
{
    unsigned q = 0u;
    unsigned r = 0u;
    int i;

    if (d == 0u) {
        q = ~0u;
        r = n;
    } else {
        for (i = 31; i >= 0; i--) {
            r = (r << 1) | ((n >> i) & 1u);
            if (r >= d) {
                r = r - d;
                q = q | (1u << i);
            }
        }
    }

    return ((unsigned long long)r << 32) | (unsigned long long)q;
}
