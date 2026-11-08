"""Identity-based runtime inventory. Instances are retained until explicitly removed."""
_instances = {}


def track(instance):
    _instances[id(instance)] = instance
    notify()


def untrack(instance):
    _instances.pop(id(instance), None)
    notify()


def instances():
    return list(_instances.values())


_revision = 0


def notify():
    global _revision
    _revision += 1


def revision():
    return _revision
