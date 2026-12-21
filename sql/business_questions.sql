-- Zippto Night Owl: Reproducible SQL Queries for the 12 Business Questions
-- Database: data/cleaned/zippto.db (SQLite)

-- Q01_delivered_orders_all_16w
SELECT COUNT(*) AS delivered_orders_clean
        FROM orders_clean;

-- Q02_net_gmv_by_city_since_launch
SELECT
            city,
            COUNT(*) AS orders,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
            ROUND(SUM(gmv - refund_gmv), 2) AS net_gmv,
            RANK() OVER (ORDER BY SUM(gmv - refund_gmv) DESC) AS city_rank
        FROM orders_clean
        WHERE since_launch = 1
        GROUP BY city
        ORDER BY net_gmv DESC;

-- Q03_night_order_share_since_launch
SELECT
            SUM(is_night) AS night_orders,
            COUNT(*) AS total_orders,
            ROUND(100.0 * SUM(is_night) / COUNT(*), 2) AS night_share_pct
        FROM orders_clean
        WHERE since_launch = 1;

-- Q04_aov_night_vs_day_since_launch
SELECT
            day_or_night,
            COUNT(*) AS orders,
            ROUND(AVG(gmv), 2) AS avg_gmv_aov,
            ROUND(AVG(gmv - discount), 2) AS avg_net_order_value,
            ROUND(AVG(gmv - refund_gmv), 2) AS avg_net_gmv_after_refunds
        FROM orders_clean
        WHERE since_launch = 1
        GROUP BY day_or_night
        ORDER BY day_or_night DESC;

-- Q05_ontime_pct_night_vs_day_since_launch
SELECT
            day_or_night,
            COUNT(*) AS orders,
            SUM(CAST(on_time AS INT)) AS on_time_orders,
            ROUND(100.0 * AVG(on_time), 2) AS on_time_pct,
            ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
            ROUND(AVG(promised_minutes), 2) AS avg_promised_min
        FROM orders_clean
        WHERE since_launch = 1
        GROUP BY day_or_night
        ORDER BY day_or_night DESC;

-- Q06_contribution_margin_night_vs_day_since_launch
WITH night_fixed AS (
            SELECT SUM(night_store_cost) AS total_night_store_cost
            FROM store_nights
        )
        SELECT
            o.day_or_night,
            COUNT(*) AS orders,
            ROUND(AVG(o.gmv), 2) AS avg_gmv,
            ROUND(AVG(o.discount), 2) AS avg_discount,
            ROUND(AVG(o.goods_margin), 2) AS avg_goods_gm_22pct,
            ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee,
            ROUND(AVG(o.net_revenue), 2) AS avg_net_revenue,
            ROUND(AVG(o.rider_cost_per_order), 2) AS avg_rider_cost,
            ROUND(AVG(o.packaging_cost), 2) AS avg_packaging_cost,
            ROUND(AVG(o.variable_cm), 2) AS avg_variable_cm,
            ROUND(CASE WHEN o.day_or_night = 'Night' THEN nf.total_night_store_cost / COUNT(*) ELSE 0.0 END, 2) AS avg_night_store_cost,
            ROUND(AVG(o.net_revenue - o.rider_cost_per_order - o.packaging_cost)
                  - CASE WHEN o.day_or_night = 'Night' THEN nf.total_night_store_cost / COUNT(*) ELSE 0.0 END, 2) AS cm_per_order,
            ROUND(AVG(o.cm_net_of_refund_gm), 2) AS cm_per_order_incl_refund_gm_loss,
            ROUND(AVG(o.cm_full_refund_loss), 2) AS cm_per_order_incl_full_refund_loss,
            ROUND(SUM(o.contribution_margin), 2) AS total_cm
        FROM orders_clean o
        CROSS JOIN night_fixed nf
        WHERE o.since_launch = 1
        GROUP BY o.day_or_night, nf.total_night_store_cost
        ORDER BY o.day_or_night DESC;

-- Q07_city_most_negative_night_cm
WITH city_fixed AS (
            SELECT city, SUM(night_store_cost) AS city_night_store_cost, COUNT(*) AS store_nights
            FROM store_nights
            GROUP BY city
        )
        SELECT
            o.city,
            COUNT(*) AS night_orders,
            cf.store_nights,
            ROUND(CAST(COUNT(*) AS FLOAT) / cf.store_nights, 2) AS orders_per_store_night,
            ROUND(AVG(o.gmv), 2) AS avg_gmv,
            ROUND(AVG(o.discount), 2) AS avg_discount,
            ROUND(AVG(o.delivery_fee), 2) AS avg_fee,
            ROUND(AVG(o.net_revenue), 2) AS avg_net_rev,
            ROUND(AVG(o.rider_cost_per_order), 2) AS avg_rider,
            ROUND(AVG(o.packaging_cost), 2) AS avg_pkg,
            ROUND(AVG(o.variable_cm), 2) AS avg_variable_cm,
            ROUND(cf.city_night_store_cost / COUNT(*), 2) AS avg_night_store_cost,
            ROUND(AVG(o.variable_cm) - cf.city_night_store_cost / COUNT(*), 2) AS cm_per_night_order,
            ROUND(SUM(o.contribution_margin), 2) AS total_night_cm
        FROM orders_clean o
        JOIN city_fixed cf ON o.city = cf.city
        WHERE o.since_launch = 1 AND o.is_night = 1
        GROUP BY o.city, cf.city_night_store_cost, cf.store_nights
        ORDER BY cm_per_night_order ASC;

-- Q08_night_repeat_rate_since_launch
WITH per_cust AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM orders_clean
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY customer_id
        )
        SELECT
            COUNT(*) AS night_customers,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
            ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct,
            ROUND(AVG(night_orders), 2) AS avg_night_orders_per_buyer
        FROM per_cust;

-- Q09_refund_rate_night_vs_day_since_launch
SELECT
            day_or_night,
            COUNT(*) AS orders,
            SUM(is_refunded) AS refunded_orders,
            ROUND(100.0 * SUM(is_refunded) / COUNT(*), 2) AS order_refund_rate_pct,
            ROUND(SUM(gmv), 2) AS gross_gmv,
            ROUND(SUM(refund_gmv), 2) AS refunded_gmv,
            ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS gmv_refund_rate_pct
        FROM orders_clean
        WHERE since_launch = 1
        GROUP BY day_or_night
        ORDER BY day_or_night DESC;

-- Q09_naive_by_refund_timestamp_comparison
SELECT
            CASE WHEN CAST(SUBSTR(refund_created_at_ist, 12, 2) AS INT) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS refund_ts_band,
            COUNT(*) AS refund_rows,
            ROUND(SUM(refund_gmv), 2) AS refunded_gmv
        FROM refunds_clean
        WHERE refund_created_at_ist >= '2026-09-28 00:00:00'
        GROUP BY refund_ts_band
        ORDER BY refund_ts_band DESC;

-- Q10_duplicate_order_rows_removed
SELECT
            COUNT(*) AS total_raw_rows,
            COUNT(DISTINCT order_id) AS unique_order_ids,
            COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
        FROM raw_orders;

-- Q11_raw_rows_in_utc
SELECT
            source_system,
            COUNT(*) AS raw_rows
        FROM raw_orders
        GROUP BY source_system;

-- Q12_experiment_night_orders_per_assigned_user
WITH assigned AS (
            SELECT experiment_group, COUNT(*) AS assigned_users
            FROM experiment_assignment
            GROUP BY experiment_group
        ),
        night_by_group AS (
            SELECT
                experiment_group,
                COUNT(*) AS night_orders,
                COUNT(DISTINCT customer_id) AS night_buyers
            FROM orders_clean
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY experiment_group
        )
        SELECT
            a.experiment_group,
            a.assigned_users,
            n.night_buyers,
            n.night_orders,
            ROUND(100.0 * n.night_buyers / a.assigned_users, 2) AS night_conversion_pct,
            ROUND(CAST(n.night_orders AS FLOAT) / a.assigned_users, 4) AS night_orders_per_assigned_user,
            ROUND(CAST(n.night_orders AS FLOAT) / n.night_buyers, 4) AS night_orders_per_buyer
        FROM assigned a
        JOIN night_by_group n ON a.experiment_group = n.experiment_group
        ORDER BY a.experiment_group DESC;

