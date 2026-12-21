# Resultados de políticas

Esta carpeta conserva lotes compactos destinados a versionarse. Cada resultado
por seed incluye los cinco KPIs finales, inventario, stock cero, metadata,
hashes de fuentes y diagnósticos de mecanismo.

Los Excel y reporters diarios completos se reservan para diagnósticos locales y
se escriben bajo `results/`, que Git ignora. La metodología y los comandos están
en [POLICY_EXPERIMENTS.md](../POLICY_EXPERIMENTS.md).

La carpeta `task2_policy_g_7000_30seeds/` contiene la comparación final
provisional Baseline vs. Policy G con 30 pares de réplicas. Su `report.md` resume
medias, variabilidad, intervalos, mecanismo, efectos adversos y limitaciones;
los CSV y JSON permiten reproducir las tablas y auditar cada seed.

