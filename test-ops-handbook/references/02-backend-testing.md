# 02 · 后端测试：单测 / 集成 / API / E2E（含可复制代码）

> 痛点：你业务逻辑写在 Service 里，但一上来就 @SpringBootTest 把整个 Spring 容器拉起来，一个测试 3 秒，一千个测试 50 分钟——开发根本不跑。正确姿势：能纯单测的别拉容器，要验 DB 的才上集成，接口层单独验。

---

## 一、单元测试（按语言给最小闭环）

### Java — JUnit5 + Mockito

被测类 `OrderService`，依赖 `PaymentClient`（外部支付，要 mock）。

```java
// src/test/java/com/demo/OrderServiceTest.java
class OrderServiceTest {
    PaymentClient payment = mock(PaymentClient.class);   // 替身
    OrderService service = new OrderService(payment);

    @Test
    void should_mark_paid_when_payment_ok() {
        when(payment.charge(100)).thenReturn(true);      // Stub 返回值

        Order o = service.pay(new Order(100));

        assertEquals(OrderStatus.PAID, o.getStatus());   // 断言结果，不是断言调用
        verify(payment).charge(100);                      // 顺带确认交互
    }

    @Test
    void should_throw_when_payment_fails() {
        when(payment.charge(anyInt())).thenReturn(false);

        assertThrows(PaymentException.class, () -> service.pay(new Order(100)));
    }
}
```

跑：`mvn test` 或 `./gradlew test`。**预期输出**：`Tests run: 2, Failures: 0` → 看到这个即成功。
**踩坑**：`@Mock` 忘了 `@ExtendWith(MockitoExtension.class)`，运行时空指针 → 要么加注解要么手动 `mock()`（上面写法就不用注解）。

### Python — pytest + unittest.mock

```python
# test_order.py
from unittest.mock import MagicMock
from order import OrderService

def test_pay_marks_paid():
    payment = MagicMock()
    payment.charge.return_value = True          # Stub
    service = OrderService(payment)

    o = service.pay(Order(amount=100))

    assert o.status == "PAID"
    payment.charge.assert_called_once_with(100)  # 断言交互
```

跑：`pytest -q`。**预期输出**：`2 passed`。
**踩坑**：`MagicMock` 会"任何属性都存在"，不小心拼错方法名不会报错 → 关键接口用 `spec=PaymentClient` 限定。

### Go — testing + testify

```go
func TestPayMarksPaid(t *testing.T) {
    payment := &FakePayment{ok: true}
    svc := NewOrderService(payment)

    o := svc.Pay(Order{Amount: 100})

    assert.Equal(t, Paid, o.Status)   // github.com/stretchr/testify/assert
}
```

跑：`go test ./... -run TestPay -v`。**预期输出**：`--- PASS: TestPayMarksPaid`。

---

## 二、集成测试：真连数据库，但别慢

**原则**：单测隔离外部依赖；集成测试才起依赖。用 **Testcontainers** 起一个真实 PostgreSQL 容器，比 H2 更接近生产（H2 语法和 MySQL/PG 有差异，容易"本地绿生产红"）。

```java
@Container
static PostgreSQLContainer<?> pg = new PostgreSQLContainer<>("postgres:16");

@Test
void saves_and_reads_order() {
    // 真实 JDBC 连 pg 容器
    Order saved = repo.save(new Order(100));
    assertEquals(100, repo.findById(saved.getId()).getAmount());
}
```

**踩坑**：Testcontainers 需要本机有 Docker，CI 也要配 Docker-in-Docker 或复用服务容器。轻量替代：本地用 `docker run -e POSTGRES... postgres:16` 起库，测试连 5432，比拉整个 Spring 容器快得多。

**目录约定**：
- Maven：`src/test/java`（单测+集成混放，用 `@Tag("integration")` 区分）；Gradle 可拆 `test` / `integrationTest` 两个 source set。
- pytest：`tests/unit/`、`tests/integration/`，CI 分两步跑。

---

## 三、API / 契约测试

### REST Assured（Java 验 HTTP）

```java
given().contentType(JSON).body(new Order(100))
.when().post("/orders")
.then().statusCode(201).body("status", equalTo("CREATED"));
```

### requests + pytest（Python 验接口）

```python
def test_create_order(client):
    r = client.post("/orders", json={"amount": 100})
    assert r.status_code == 201
    assert r.json()["status"] == "CREATED"
```

**契约测试（防上下游悄悄改字段）**：用 **Pact**——消费者端记录"我期望的字段"，提供者端 CI 校验自己仍满足。微服务多的时候特别值，避免"我改了返回结构，对方半夜告警"。

---

## 四、E2E：只保黄金链路

用 **Playwright**（比 Selenium 稳、快）：

```python
def test_user_can_order(page):
    page.goto("/login"); page.fill("#user", "a"); page.fill("#pwd", "p"); page.click("#submit")
    page.click("text=下单"); page.fill("#amount", "100"); page.click("text=确认")
    assert page.locator("text=下单成功").is_visible()
```

**踩坑**：
- E2E 最易 flaky（网络、动画、时序）→ 用 `page.wait_for_selector` 而非 `sleep`，用 `data-testid` 而非 CSS 类名定位。
- 别用 E2E 测所有分支，只测"登录→下单→确认"主链路，其余交给单测/集成。

---

## 五、工程深度：测试分层如何映射 CI

```
CI 流水线：
  stage test-unit      → 单测，< 2min，每次 push 必跑（门禁）
  stage test-integration→ 集成，每次 push 跑（或合并前）
  stage e2e            → 黄金链路，合并到 main / 发布前跑
  stage deploy         → 全绿才放行
```
把慢的放后面、放少跑，快的放最前高频跑——开发者反馈循环才短。测试不分层，所有事都卡在"等测试"，最终大家选择不跑测试，债就滚起来了。
