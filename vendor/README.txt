Copie locali delle librerie esterne, così i visitatori non contattano Google, Cloudflare o jsDelivr.

three-r128/          three.js r128 (licenza MIT), identico byte per byte a
                     cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js e
                     cdn.jsdelivr.net/npm/three@0.128.0/examples/js/...
                     Gli hash "integrity" in index.html devono restare quelli: se un file cambia, non si carica.
space-grotesk-v22/   font Space Grotesk (SIL Open Font License 1.1) da fonts.gstatic.com,
                     versione variabile: copre i pesi 400-700. Tre parti: latin, latin-ext, vietnamese.

Le cartelle hanno la versione nel nome: vercel.json le mette in cache per un anno.
Per aggiornare una libreria, usa una cartella nuova (es. three-r129) e aggiorna index.html.
