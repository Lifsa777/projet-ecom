-- Vérifier le comptage
SELECT COUNT(*) FROM d_clients;
SELECT COUNT(*) FROM d_produits;
SELECT COUNT(*) FROM d_vendeurs;
SELECT COUNT(*) FROM d_temps;
SELECT COUNT(*) FROM f_ventes;

-- Vérifier le chargement
SELECT * FROM f_ventes LIMIT 10;
SELECT * FROM d_clients LIMIT 10;
SELECT * FROM d_produits LIMIT 10;
SELECT * FROM d_vendeurs LIMIT 10;
SELECT * FROM d_temps LIMIT 10;

-- Vérifier l'analyse
SELECT d.client_etat,
 SUM(f.prix) AS total_ventes FROM f_ventes f
  JOIN d_clients d ON f.client_id_unique = d.client_id_unique
   GROUP BY d.client_etat ORDER BY total_ventes DESC;

