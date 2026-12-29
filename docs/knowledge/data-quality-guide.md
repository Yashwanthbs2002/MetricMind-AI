# Data quality guide

Every check compares the chosen period with the 28 days before it. A check that fails means the
metric cannot be trusted yet. A warning means the result is doubtful.

## Missing hours

The check `missing_hours` looks for a run of hours without orders. An empty hour at night is
normal, and an empty afternoon is not, so each hour counts by the orders it usually has. The
check fails when the gap usually holds 10% or more of the orders. What to do: find out whether
the source system or the export stopped at that time, then load the missing hours again.

## Late data

The check `late_data` fails when orders stop before the period ends. The usual causes are a
load that has not run yet or an export that was cut off. What to do: wait for the next load, or
run it by hand, and then investigate again.

## Duplicate orders

The check `duplicate_orders` counts orders from the same person, in the same hour, with the same
value, under different order IDs. The usual cause is a file that was sent or loaded twice with
new IDs. It fails at 2% of orders. Copies that arrive in a later hour are not found.

## Orders without items

The check `orders_without_items` fails when far more orders than usual have no items. Revenue
then looks too low, while the number of orders looks normal. The usual cause is an items file
that loaded only in part.

## Empty categories

The check `empty_categories` fails when many more items than usual have no product category.
Total revenue is still correct, but a breakdown by category is not.

## Missing payments

The check `missing_payments` fails when orders have no payment record. Almost every order in
the dataset has one.

## Unknown states

The check `unknown_states` finds state codes that do not exist in Brazil. A breakdown by state
cannot be trusted when it fails.

## Price level

The check `price_level` compares the median item price with the one before. A price that is
suddenly twice as high or half as high usually means a changed unit, such as cents loaded as
whole reais.

## Last loads

The check `last_loads` fails when the newest load of any table did not finish, or when 5% or
more of its rows were rejected. The reasons are in the table `audit.rejected_rows`.

## Schema

The check `schema` fails when a column is missing or new in the database. A renamed column in a
file is found earlier: the loader refuses the whole file and changes nothing.
