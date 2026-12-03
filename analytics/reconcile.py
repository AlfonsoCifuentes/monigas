"""Small pure reference function. No leak diagnosis; quality gate supplied upstream."""
def reconcile(opening, deliveries, sales, adjustments, measured, quality='VALID_INPUT'):
    if quality != 'VALID_INPUT' or any(v is None for v in (opening, deliveries, sales, adjustments, measured)):
        return None, None, None
    theoretical = opening + deliveries - sales + adjustments
    deviation = measured - theoretical
    return theoretical, deviation, (100 * deviation / theoretical if theoretical > 0 else None)
