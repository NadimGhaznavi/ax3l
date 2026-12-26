-- Neuromancer. Read from the two restored MariaDB databases.
-- Use the version at submission. SnakeLab's project_version is independent.
SELECT status, COUNT(*) AS runs, SUM(episode_count) AS games,
       MIN(started_at) AS first_start_utc, MAX(completed_at) AS last_end_utc,
       MAX(high_score) AS best_game
FROM snakelab.simulation_runs
GROUP BY status;

SELECT r.status, COUNT(*) AS submissions, COUNT(DISTINCT c.seed) AS seeds,
       SUM(r.episode_count) AS games, MIN(r.started_at) AS first_start_utc,
       MAX(r.completed_at) AS last_end_utc, MAX(r.high_score) AS best_game
FROM ax3l.events AS e
LEFT JOIN snakelab.simulation_runs AS r
  ON r.run_id = e.process_id COLLATE utf8mb4_unicode_ci
LEFT JOIN snakelab.configurations AS c ON c.run_id = r.run_id
WHERE e.name = 'simulation_submitted' AND e.ax3l_version LIKE '3.%'
GROUP BY r.status;

-- Follow the two scores of 58 and the final seed through the event log.
SELECT r.id, e.ax3l_version, r.project_version, c.seed, r.high_score,
       c.training_batch_size, c.epsilon_initial, c.epsilon_decay,
       c.training_learning_rate, c.model_hidden_size, r.run_id
FROM snakelab.simulation_runs AS r
JOIN snakelab.configurations AS c USING (run_id)
JOIN ax3l.events AS e ON r.run_id = e.process_id COLLATE utf8mb4_unicode_ci
WHERE e.name = 'simulation_submitted'
  AND r.id IN (3000,3062,3127,6035,6099,6167,7910,7928,7946)
ORDER BY r.id;

-- Only changes with both accepted records inside the 3.x period count.
-- One side is selected from multiple trials. The fresh baseline is a single trial.
WITH accepted AS (
    SELECT h.seed, h.score,
           LAG(h.seed) OVER (ORDER BY h.event_id) AS prior_seed,
           LAG(h.score) OVER (ORDER BY h.event_id) AS prior_score
    FROM ax3l.experiment_highscores AS h
    JOIN ax3l.events AS g USING (event_id)
    JOIN ax3l.events AS s ON s.process_id = g.process_id
    WHERE s.name = 'simulation_submitted' AND s.ax3l_version LIKE '3.%'
)
SELECT COUNT(*) AS changes, SUM(score < prior_score) AS lower,
       SUM(score = prior_score) AS tied, SUM(score > prior_score) AS higher
FROM accepted
WHERE seed <> prior_seed;

-- How representative was the best game in run 6099?
SELECT DISTINCT COUNT(*) OVER () AS games, MEDIAN(score) OVER () AS median_game,
       MAX(score) OVER () AS best_game, SUM(score >= 50) OVER () AS games_at_least_50
FROM snakelab.simulation_episodes
WHERE run_id = 'bcdf0c71-3303-419a-bd42-79588f61dab0';

-- A rejected proposal and its correction on seed 2045.
SELECT e.event_id, e.name, m.content
FROM ax3l.events AS e JOIN ax3l.event_messages AS m USING (event_id)
WHERE e.event_id IN (135769,135775,135782);
