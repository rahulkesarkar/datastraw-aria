from app.db import ORIGINAL_ORDERS, Order, reset_demo_orders


def test_reset_demo_data_restores_all_original_orders(db_session):
    order = db_session.get(Order, "ORD-103")
    assert order is not None
    order.status = "Cancelled"
    db_session.delete(db_session.get(Order, "ORD-104"))
    db_session.commit()

    reset_demo_orders(db_session)

    restored = db_session.query(Order).order_by(Order.order_id).all()
    assert len(restored) == 6
    assert [row.order_id for row in restored] == [row["order_id"] for row in ORIGINAL_ORDERS]
    assert db_session.get(Order, "ORD-103").status == "Processing"
    assert db_session.get(Order, "ORD-104").status == "Delivered"
