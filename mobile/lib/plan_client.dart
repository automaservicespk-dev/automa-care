class PlanAccess {
  const PlanAccess(this.plan, this.features);
  final String? plan;
  final List<String> features;
}

abstract interface class PlanClient {
  Future<PlanAccess> planAccess();
}
